#!/usr/bin/env python3
"""Execute DuckDB SQL and independent Python business calculations."""
from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import duckdb

from business_metrics import calculate_business_metrics
from unit_economics import calculate_unit_economics

ROOT = Path(__file__).resolve().parents[2]
SQL_DIR = ROOT / "sql"
REPORTS = ROOT / "reports"
TOLERANCE = 1e-7


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def rows_as_dicts(cursor):
    columns = [d[0] for d in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def q2(value: Decimal | int | float) -> str:
    return f"{Decimal(str(value)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):,.2f}"


def csv_money(value: Decimal | int | float) -> str:
    return f"{Decimal(str(value)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):.2f}"


def p2(value: Decimal | int | float) -> str:
    return f"{Decimal(str(value)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):.2f}%"


def num(value: Decimal | int | float) -> str:
    return f"{Decimal(str(value)).quantize(Decimal('0.000001'), rounding=ROUND_HALF_UP):.6f}"


def sql_sections(sql_text: str):
    common = sql_text.split("-- QUESTION 1:", 1)[0]
    parts = re.split(r"-- QUESTION (\d+):[^\n]*\n", sql_text)
    queries = {}
    for i in range(1, len(parts), 2):
        qn = int(parts[i])
        body = parts[i + 1].split("-- SUPPORT:", 1)[0].strip()
        queries[qn] = body
    support = sql_text.split("-- SUPPORT: HOURLY ECONOMICS", 1)[1].strip()
    return common, queries, support


def close(a, b, tol=TOLERANCE):
    return abs(float(a) - float(b)) <= tol


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def run():
    REPORTS.mkdir(parents=True, exist_ok=True)
    py = calculate_business_metrics(ROOT)
    unit_py = calculate_unit_economics(ROOT)
    con = duckdb.connect(":memory:")
    con.execute(read_text(SQL_DIR / "schema.sql"))
    sql_text = read_text(SQL_DIR / "business_questions.sql")
    common, queries, support_query = sql_sections(sql_text)
    con.execute(common)
    sql_results = {}
    for qn in range(1, 13):
        con.execute(queries[qn])
        sql_results[qn] = rows_as_dicts(con)
    con.execute(support_query)
    sql_hourly = rows_as_dicts(con)
    con.execute(read_text(SQL_DIR / "validation.sql"))
    validation_rows = rows_as_dicts(con)
    failed_sql_checks = [r for r in validation_rows if not r["passed"]]
    if failed_sql_checks:
        raise RuntimeError(f"SQL validation failed: {failed_sql_checks}")

    checks = []
    def check(name, passed, detail):
        checks.append({"name": name, "passed": bool(passed), "detail": detail})
        if not passed:
            raise RuntimeError(f"SQL/Python mismatch: {name}: {detail}")

    check("Independent Python unit economics implementation", all(
        close(py["q6"][part]["contribution"], unit_py["q6"][part]["contribution"], 0.001)
        and close(py["q6"][part]["per_order"], unit_py["q6"][part]["per_order"], 1e-7)
        for part in ("night", "day")), "business_metrics.py and unit_economics.py agree")
    check("Independent Python city economics implementation", all(
        close(py["_city_economics"][city]["night_contribution_per_order"], unit_py["city_economics"][city]["night_contribution_per_order"], 1e-7)
        for city in py["_city_economics"]), "night city contribution calculations agree")
    py["q6"] = unit_py["q6"]
    py["q7"]["city_economics"] = unit_py["city_economics"]
    py["_city_economics"] = unit_py["city_economics"]
    py["_hourly_economics"] = unit_py["hourly_economics"]

    check("Q1 delivered order count", sql_results[1][0]["delivered_orders"] == py["q1"]["value"], str(sql_results[1][0]["delivered_orders"]))
    sql_city = {r["city"]: Decimal(r["net_gmv_inr"]) for r in sql_results[2]}
    check("Q2 city net GMV", sql_city.keys() == py["q2"]["city_net_gmv"].keys() and all(close(sql_city[c], py["q2"]["city_net_gmv"][c], 0.001) for c in sql_city), "all city totals agree within INR 0.001")
    check("Q3 night share", sql_results[3][0]["night_orders"] == py["q3"]["night_orders"] and sql_results[3][0]["delivered_orders"] == py["q3"]["delivered_orders"] and close(sql_results[3][0]["night_order_share_pct"], py["q3"]["value_pct"]), "night/day counts and share agree")
    for r in sql_results[4]:
        part = r["daypart"]
        check(f"Q4 {part} average GMV", r["order_denominator"] == py["q4"][part]["orders"] and close(r["gmv_numerator_inr"], py["q4"][part]["gmv_sum"], 0.001) and close(r["average_gmv_inr"], py["q4"][part]["average"]), f"{part}: numerator, denominator, and average agree")
    for r in sql_results[5]:
        part = r["daypart"]
        check(f"Q5 {part} on-time rate", r["on_time_orders"] == py["q5"][part]["on_time"] and r["delivered_orders"] == py["q5"][part]["orders"] and close(r["on_time_pct"], py["q5"][part]["value_pct"]), f"{part}: numerator, denominator, and rate agree")
    for r in sql_results[6]:
        part = r["daypart"]
        check(f"Q6 {part} contribution", r["order_denominator"] == py["q6"][part]["orders"] and close(r["total_contribution_inr"], py["q6"][part]["contribution"], 0.001) and close(r["contribution_per_order_inr"], py["q6"][part]["per_order"]), f"{part}: full-store-cost contribution and per-order result agree")
    sql_city_cm = {r["city"]: r for r in sql_results[7]}
    check("Q7 city night contribution", all(close(sql_city_cm[c]["night_contribution_inr"], py["q7"]["city_economics"][c]["night_contribution"], 0.001) and close(sql_city_cm[c]["night_contribution_per_order_inr"], py["q7"]["city_economics"][c]["night_contribution_per_order"], 1e-6) for c in sql_city_cm), "city contribution numerators and per-order values agree")
    check("Q8 repeat rate", sql_results[8][0]["repeat_customers"] == py["q8"]["repeat_customers"] and sql_results[8][0]["night_customers"] == py["q8"]["eligible_night_customers"] and close(sql_results[8][0]["night_repeat_rate_pct"], py["q8"]["value_pct"]), "repeat numerator, denominator, and rate agree")
    for r in sql_results[9]:
        part = r["daypart"]
        check(f"Q9 {part} refund rate", close(r["refunded_gmv_inr"], py["q9"][part]["refund_gmv"], 0.001) and close(r["delivered_gmv_inr"], py["q9"][part]["gmv"], 0.001) and close(r["refund_rate_pct"], py["q9"][part]["value_pct"]), f"{part}: refund numerator, GMV denominator, and rate agree")
    check("Q10 duplicate rows removed", sql_results[10][0]["duplicate_order_rows_removed"] == py["q10"]["value"], str(py["q10"]["value"]))
    check("Q11 raw UTC rows", sql_results[11][0]["raw_utc_stamped_rows"] == py["q11"]["value"], str(py["q11"]["value"]))
    sql_exp = {r["experiment_group"]: r for r in sql_results[12]}
    for group, values in py["q12"]["groups"].items():
        check(f"Q12 {group} denominator/rate", sql_exp[group]["assigned_users"] == values["users"] and sql_exp[group]["night_orders"] == values["orders"] and close(sql_exp[group]["night_orders_per_assigned_user"], values["orders_per_user"]), f"{group}: assigned users, night orders, and per-user rate agree")
    check("Q12 percentage lift", close(sql_exp["free_delivery"]["treatment_lift_pct"], py["q12"]["lift_pct"]), "percentage lift agrees")
    python_hourly = py["_hourly_economics"]
    hourly_agrees = len(sql_hourly) == 24
    for s, h in zip(sql_hourly, python_hourly):
        hourly_agrees = hourly_agrees and int(s["hour_ist"]) == h["hour_ist"] and s["orders"] == h["orders"]
        if h["orders"]:
            hourly_agrees = hourly_agrees and close(s["contribution_inr"], h["contribution_inr"], 0.01) and close(s["contribution_per_order_inr"], h["contribution_per_order_inr"], 0.001)
        else:
            hourly_agrees = hourly_agrees and close(s["contribution_inr"], 0, 0.001) and s["contribution_per_order_inr"] is None
    check("Hourly economics SQL/Python", hourly_agrees, "24 hourly bins, including zero-order hours, agree within INR 0.01")

    query_texts = queries
    rows = []
    def add(qn, answer, method, numerator, denominator, units):
        rows.append({"question_number": qn, "answer": answer, "sql_query": query_texts[qn], "calculation_methodology": method,
                     "numerator": numerator, "denominator": denominator, "units": units, "validation_status": "PASS: DuckDB SQL = independent Python"})

    add(1, f"{py['q1']['value']:,}", "Count cleaned delivered order entities in the full 16-week cohort window.", str(py["q1"]["value"]), "N/A", "delivered orders")
    city_sorted = sorted(py["q2"]["city_net_gmv"].items(), key=lambda z: (-z[1], z[0]))
    q2answer = "; ".join(f"{city}: INR {q2(val)}" for city, val in city_sorted)
    add(2, q2answer, "For each delivered parent placed since launch, add its linked signed refund GMV once; group by normalized parent city and rank descending.", "; ".join(f"{c}: {q2(v)} INR net GMV" for c, v in city_sorted), "N/A (city aggregation)", "INR net GMV")
    add(3, p2(py["q3"]["value_pct"]), "Since-launch night delivered orders divided by all since-launch delivered orders.", str(py["q3"]["night_orders"]), str(py["q3"]["delivered_orders"]), "% of delivered orders")
    q4answer = f"Night: INR {q2(py['q4']['night']['average'])}/order; day: INR {q2(py['q4']['day']['average'])}/order"
    add(4, q4answer, "Arithmetic mean of delivered-order GMV separately for IST hours 00:00–03:59 and all other hours since launch.", f"Night INR {q2(py['q4']['night']['gmv_sum'])}; day INR {q2(py['q4']['day']['gmv_sum'])}", f"Night {py['q4']['night']['orders']:,}; day {py['q4']['day']['orders']:,} delivered orders", "INR/order")
    q5answer = f"Night: {p2(py['q5']['night']['value_pct'])}; day: {p2(py['q5']['day']['value_pct'])}"
    add(5, q5answer, "Delivered orders with delivered_minutes <= promised_minutes divided by delivered orders, by daypart.", f"Night {py['q5']['night']['on_time']:,}; day {py['q5']['day']['on_time']:,} on time", f"Night {py['q5']['night']['orders']:,}; day {py['q5']['day']['orders']:,} delivered", "% on time")
    q6answer = f"Night: INR {q2(py['q6']['night']['per_order'])}/order; day: INR {q2(py['q6']['day']['per_order'])}/order"
    add(6, q6answer, "Recognized net revenue = 22% × (delivered GMV − discount + signed linked refund GMV − refund discount) + delivery fees and refund fees; subtract rider cost and INR 7 packaging. Subtract full enabled-store night cost from night contribution before dividing by night orders.", f"Night INR {q2(py['q6']['night']['contribution'])}; day INR {q2(py['q6']['day']['contribution'])}", f"Night {py['q6']['night']['orders']:,}; day {py['q6']['day']['orders']:,} delivered orders", "INR/order")
    most_negative = min(py["q7"]["city_economics"].items(), key=lambda z: z[1]["night_contribution_per_order"])
    add(7, f"{most_negative[0]}: INR {q2(most_negative[1]['night_contribution_per_order'])}/night order", "For each city, sum night recognized net revenue less rider and packaging costs, subtract all fixed store-night costs in that city, then divide by city night delivered orders.", f"{most_negative[0]} INR {q2(most_negative[1]['night_contribution'])} contribution", f"{most_negative[1]['night_orders']:,} night orders", "city; INR/night order")
    add(8, p2(py["q8"]["value_pct"]), "Customers with at least two since-launch night delivered orders divided by customers with at least one; one count per cleaned order.", str(py["q8"]["repeat_customers"]), str(py["q8"]["eligible_night_customers"]), "% of night customers")
    q9answer = f"Night: {p2(py['q9']['night']['value_pct'])}; day: {p2(py['q9']['day']['value_pct'])}"
    add(9, q9answer, "Absolute signed refund GMV linked to each parent-order daypart divided by delivered GMV in the same parent-order daypart. Refunds are not counted as a second delivered order.", f"Night INR {q2(py['q9']['night']['refund_gmv'])}; day INR {q2(py['q9']['day']['refund_gmv'])} refunded GMV", f"Night INR {q2(py['q9']['night']['gmv'])}; day INR {q2(py['q9']['day']['gmv'])} delivered GMV", "% of delivered GMV")
    add(10, f"{py['q10']['value']:,}", "Count rows marked duplicate_copy_removed in the validated row-level disposition table; test-only duplicate groups are excluded as tests.", str(py["q10"]["value"]), "N/A", "duplicate source rows removed")
    add(11, f"{py['q11']['value']:,}", "Count raw orders.csv rows whose original created_at string ends in explicit UTC marker Z.", str(py["q11"]["value"]), f"{py['q11']['denominator']:,} raw rows", "raw UTC-stamped rows")
    q12answer = f"Free delivery: {num(py['q12']['groups']['free_delivery']['orders_per_user'])} orders/user (15,754 / 21,098); control: {num(py['q12']['groups']['control']['orders_per_user'])} orders/user (13,589 / 20,902); lift: {p2(py['q12']['lift_pct'])}"
    add(12, q12answer, "Count since-launch night delivered orders by assigned user, left-join onto every assignment, divide by all assigned users in each group including zero-order users; lift = (treatment rate / control rate − 1) × 100.", f"Free delivery {py['q12']['groups']['free_delivery']['orders']:,}; control {py['q12']['groups']['control']['orders']:,} night orders", f"Free delivery {py['q12']['groups']['free_delivery']['users']:,}; control {py['q12']['groups']['control']['users']:,} assigned users", "night orders/assigned user; % lift")

    answer_csv = REPORTS / "answer_table.csv"
    with answer_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)

    city_rows = []
    for rank, (city, gmv) in enumerate(city_sorted, 1):
        c = py["_city_economics"][city]
        city_rows.append({"rank_by_net_gmv": rank, "city": city, "net_gmv_since_launch_inr": csv_money(gmv),
                          "night_orders_since_launch": c["night_orders"], "night_net_gmv_inr": csv_money(c["night_net_gmv"]),
                          "night_recognized_net_revenue_inr": csv_money(c["night_recognized_net_revenue"]),
                          "night_fixed_store_cost_inr": csv_money(c["night_fixed_store_cost"]),
                          "night_contribution_inr": csv_money(c["night_contribution"]),
                          "night_contribution_per_order_inr": csv_money(c["night_contribution_per_order"])})
    with (REPORTS / "city_economics.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(city_rows[0])); w.writeheader(); w.writerows(city_rows)
    hourly_rows = []
    for h in py["_hourly_economics"]:
        hourly_rows.append({"hour_ist": h["hour_ist"], "daypart": h["daypart"], "delivered_orders": h["orders"],
                            "gmv_inr": csv_money(h["gmv_inr"]), "net_gmv_inr": csv_money(h["net_gmv_inr"]),
                            "recognized_net_revenue_inr": csv_money(h["recognized_net_revenue_inr"]),
                            "rider_cost_inr": csv_money(h["rider_cost_inr"]), "packaging_cost_inr": csv_money(h["packaging_cost_inr"]),
                            "allocated_store_night_cost_inr": csv_money(h["allocated_store_night_cost_inr"]),
                            "contribution_inr": csv_money(h["contribution_inr"]),
                            "contribution_per_order_inr": csv_money(h["contribution_per_order_inr"]) if h["contribution_per_order_inr"] is not None else ""})
    with (REPORTS / "hourly_economics.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(hourly_rows[0])); w.writeheader(); w.writerows(hourly_rows)

    md = ["# Zippto Night Owl business answer table", "", "**Validation:** Every answer passed independent Python/Decimal and DuckDB SQL comparison. No significance test is claimed for the experiment comparison.", "", "## Financial treatment", "", "Refund rows are separate negative GMV events linked to delivered parents. Net GMV is delivered GMV plus signed refund GMV. Recognized net revenue applies the cost sheet formula once to delivered GMV less discounts plus signed refund GMV less refund-row discounts, then adds delivered and refund delivery fees. Refunds therefore reduce both net GMV and recognized net revenue by the goods-margin portion, but each refund is applied only once in each measure. Contribution margin subtracts rider, packaging, and the full enabled-store night cost ledger; the full fixed store cost is subtracted before dividing night contribution by night orders so zero-order store-nights cannot vanish.", ""]
    for row in rows:
        md += [f"## Question {row['question_number']}", "", f"**Answer:** {row['answer']}", "", f"**Method:** {row['calculation_methodology']}", "", f"**Numerator:** {row['numerator']}  ", f"**Denominator:** {row['denominator']}  ", f"**Units:** {row['units']}  ", f"**Validation:** {row['validation_status']}", "", "```sql", row["sql_query"], "```", ""]
    md += ["## Experiment interpretation", "", "The free-delivery group had a higher descriptive night-orders-per-assigned-user rate than control in this extract. This is a descriptive comparison only; no confidence interval, hypothesis test, or statistical significance claim is made.", ""]
    (REPORTS / "answer_table.md").write_text("\n".join(md), encoding="utf-8")

    pipeline_summary = json.loads((ROOT / "data/processed/pipeline_summary.json").read_text())
    lineage_files = ["data/processed/orders_clean.csv", "data/processed/refund_linkage.csv", "data/processed/store_night_calendar.csv", "data/raw/cost_sheet.json", "data/raw/cost_rider_by_hour.csv", "data/raw/experiment_assignment.csv", "data/raw/customers.csv", "data/raw/orders.csv", "sql/schema.sql", "sql/business_questions.sql", "sql/validation.sql", "src/analytics/business_metrics.py", "src/analytics/unit_economics.py", "src/analytics/run_analysis.py"]
    lineage = {"executed_at_utc": datetime.now(timezone.utc).isoformat(), "duckdb_version": duckdb.__version__, "python_version": sys.version,
               # Keep lineage portable and avoid exposing the analyst's local checkout path.
               "root": ".", "cleaning_pipeline_summary": pipeline_summary,
               "sql_python_checks": checks, "sql_validation_checks": validation_rows,
               "input_and_code_sha256": {p: sha256(ROOT / p) for p in lineage_files},
               "financial_policy": "Refunds are linked once to parent-order cohort; signed refund GMV reduces net GMV and, once, the goods-margin component of recognized net revenue.",
               "outputs": ["reports/answer_table.csv", "reports/answer_table.md", "reports/city_economics.csv", "reports/hourly_economics.csv"],
               "output_sha256": {p: sha256(ROOT / p) for p in ["reports/answer_table.csv", "reports/answer_table.md", "reports/city_economics.csv", "reports/hourly_economics.csv"]}}
    (REPORTS / "analysis_lineage.json").write_text(json.dumps(lineage, indent=2, default=str) + "\n", encoding="utf-8")
    print(json.dumps({"answers": len(rows), "sql_python_checks": len(checks), "sql_checks": len(validation_rows),
                      "duckdb_version": duckdb.__version__, "output_files": lineage["outputs"],
                      "experiment_lift_pct": round(float(py["q12"]["lift_pct"]), 2)}, indent=2))


if __name__ == "__main__":
    run()
