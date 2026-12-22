from __future__ import annotations

import json
import re
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "reports"


@st.cache_data(show_spinner="Loading validated analytical outputs…")
def load_reports() -> dict[str, pd.DataFrame | dict]:
    answer = pd.read_csv(REPORTS / "answer_table.csv", dtype={"question_number": "string"})
    city = pd.read_csv(REPORTS / "city_economics.csv")
    hourly = pd.read_csv(REPORTS / "hourly_economics.csv")
    experiment = pd.read_csv(REPORTS / "experiment_metrics.csv")
    weekly = pd.read_csv(REPORTS / "experiment_weekly.csv")
    randomization = pd.read_csv(REPORTS / "experiment_randomization.csv")
    pipeline = json.loads((ROOT / "data/processed/pipeline_summary.json").read_text())
    analysis_lineage = json.loads((REPORTS / "analysis_lineage.json").read_text())
    experiment_lineage = json.loads((REPORTS / "experiment_lineage.json").read_text())
    return {"answer": answer, "city": city, "hourly": hourly, "experiment": experiment,
            "weekly": weekly, "randomization": randomization, "pipeline": pipeline,
            "analysis_lineage": analysis_lineage, "experiment_lineage": experiment_lineage}


@st.cache_data(show_spinner="Preparing the validated order economics view…")
def load_order_economics() -> pd.DataFrame:
    """Execute the repository's existing DuckDB schema and business views once."""
    connection = duckdb.connect(database=":memory:")
    try:
        connection.execute((ROOT / "sql/schema.sql").read_text())
        connection.execute((ROOT / "sql/business_questions.sql").read_text())
        result = connection.execute("SELECT * FROM order_economics").df()
    finally:
        connection.close()
    result["cohort_date_ist"] = pd.to_datetime(result["cohort_date_ist"])
    result["customer_id"] = result["customer_id"].astype("string")
    assignments = pd.read_csv(ROOT / "data/raw/experiment_assignment.csv", dtype={"customer_id": "string"})
    result = result.merge(assignments[["customer_id", "experiment_group"]], on="customer_id", how="left", validate="many_to_one")
    return result


@st.cache_data(show_spinner="Loading customer and quality detail…")
def load_customer_dimensions() -> pd.DataFrame:
    customers = pd.read_csv(ROOT / "data/raw/customers.csv", dtype={"customer_id": "string"})
    customers["signup_date"] = pd.to_datetime(customers["signup_date"])
    assignments = pd.read_csv(ROOT / "data/raw/experiment_assignment.csv", dtype={"customer_id": "string"})
    return customers.merge(assignments[["customer_id", "experiment_group"]], on="customer_id", how="left", validate="one_to_one")


@st.cache_data(show_spinner=False)
def load_store_calendar() -> pd.DataFrame:
    calendar = pd.read_csv(ROOT / "data/processed/store_night_calendar.csv")
    calendar["night_start_date_ist"] = pd.to_datetime(calendar["night_start_date_ist"])
    return calendar


@st.cache_data(show_spinner=False)
def load_quality_detail() -> dict[str, int]:
    # Project only the four columns used by this summary from the 80 MB file.
    # DuckDB streams the aggregate without materializing every row as Python
    # strings, which reduces first-load memory on Community Cloud.
    source = ROOT / "data/processed/row_disposition.csv"
    connection = duckdb.connect(database=":memory:")
    try:
        row = connection.execute(
            """
            SELECT
                COUNT(*) FILTER (WHERE ends_with(COALESCE(created_at_original, ''), 'Z')) AS utc_z_rows,
                COUNT(*) FILTER (WHERE timestamp_provenance = 'ASSUMED_IST_APP_NAIVE') AS assumed_ist_naive_rows,
                COUNT(*) FILTER (
                    WHERE trim(COALESCE(city_original, '')) <> trim(COALESCE(city_normalized, ''))
                ) AS city_values_normalized,
                COUNT(*) AS source_rows
            FROM read_csv(?, header = true, all_varchar = true)
            """,
            [str(source)],
        ).fetchone()
    finally:
        connection.close()
    return dict(zip(("utc_z_rows", "assumed_ist_naive_rows", "city_values_normalized", "source_rows"), map(int, row)))


def _question(answer: pd.DataFrame, n: int) -> pd.Series:
    row = answer.loc[answer["question_number"].astype(str) == str(n)]
    if row.empty:
        raise ValueError(f"Validated answer table is missing question {n}")
    return row.iloc[0]


def headline_metrics(reports: dict) -> dict[str, float | int]:
    answer = reports["answer"]
    city = reports["city"]
    q1, q3, q4, q5, q6, q8 = (_question(answer, n) for n in (1, 3, 4, 5, 6, 8))
    gmv_match = re.findall(r"INR\s*([\d,]+(?:\.\d+)?)", str(q4["numerator"]))
    count_match = re.findall(r"[\d,]+", str(q4["denominator"]))
    if len(gmv_match) != 2 or len(count_match) < 2:
        raise ValueError("Could not parse validated GMV numerator and delivered-order denominators")
    aov = sum(float(v.replace(",", "")) for v in gmv_match) / sum(int(v.replace(",", "")) for v in count_match[:2])
    on_time = re.findall(r"([\d,]+)", str(q5["numerator"]))
    on_time_den = re.findall(r"([\d,]+)", str(q5["denominator"]))
    if len(on_time) < 2 or len(on_time_den) < 2:
        raise ValueError("Could not parse validated on-time numerator and denominator")
    on_time_pct = 100 * sum(int(v.replace(",", "")) for v in on_time[:2]) / sum(int(v.replace(",", "")) for v in on_time_den[:2])
    net_gmv = float(city["net_gmv_since_launch_inr"].sum())
    night_orders = int(str(_question(answer, 3)["numerator"]).replace(",", ""))
    since_launch_orders = int(str(_question(answer, 3)["denominator"]).split()[0].replace(",", ""))
    cm_night = re.search(r"Night:\s*INR\s*([+-]?[\d,]+(?:\.\d+)?)", str(q6["answer"]))
    cm_day = re.search(r"day:\s*INR\s*([+-]?[\d,]+(?:\.\d+)?)", str(q6["answer"]), flags=re.I)
    if not cm_night or not cm_day:
        raise ValueError("Could not parse validated daypart contribution margin")
    return {
        "total_delivered_orders": int(str(q1["answer"]).replace(",", "")),
        "net_gmv_since_launch": net_gmv,
        "aov_since_launch": aov,
        "night_order_share": night_orders / since_launch_orders,
        "night_contribution_per_order": float(cm_night.group(1).replace(",", "")),
        "day_contribution_per_order": float(cm_day.group(1).replace(",", "")),
        "night_repeat_rate": float(str(_question(answer, 8)["answer"]).replace("%", "")) / 100,
        "on_time_pct": on_time_pct,
    }


def filter_orders(orders: pd.DataFrame, filters: dict) -> pd.DataFrame:
    start, end = filters["date_range"]
    frame = orders.loc[(orders["cohort_date_ist"].dt.date >= start) & (orders["cohort_date_ist"].dt.date <= end)]
    if filters["city"] != "All cities":
        frame = frame.loc[frame["city"] == filters["city"]]
    week_ids = filters["weeks"]
    if week_ids:
        week_num = ((frame["cohort_date_ist"] - pd.Timestamp("2026-09-28")).dt.days // 7) + 1
        frame = frame.loc[week_num.isin(week_ids)]
    low, high = filters["hour_range"]
    frame = frame.loc[frame["hour_ist"].between(low, high)]
    if filters["daypart"] != "Both":
        frame = frame.loc[frame["daypart"] == filters["daypart"].lower()]
    if filters["experiment_group"] != "Both groups":
        frame = frame.loc[frame["experiment_group"] == filters["experiment_group"]]
    return frame.copy()


def filtered_city_table(frame: pd.DataFrame, calendar: pd.DataFrame, selected_cities: list[str] | None = None) -> pd.DataFrame:
    cities = ["Bengaluru", "Gurugram", "Hyderabad", "Mumbai"] if not selected_cities else selected_cities
    rows = []
    for city in cities:
        subset = frame.loc[frame["city"] == city]
        night = subset.loc[subset["daypart"] == "night"]
        day = subset.loc[subset["daypart"] == "day"]
        orders_n = len(subset)
        gross = float(subset["gmv_num"].sum())
        refund = float(subset["refund_gmv"].sum())
        night_costs = calendar.loc[calendar["city"] == city, "fixed_store_night_cost_inr"].astype(float).sum()
        rows.append({
            "city": city, "net_gmv_inr": float(subset["net_gmv"].sum()), "delivered_orders": orders_n,
            "night_orders": len(night), "night_share_pct": 100 * len(night) / orders_n if orders_n else None,
            "aov_inr": gross / orders_n if orders_n else None,
            "refund_rate_pct": 100 * abs(refund) / gross if gross else None,
            "night_contribution_inr": float(night["contribution_inr"].sum()),
            "day_contribution_inr": float(day["contribution_inr"].sum()),
            "night_fixed_store_cost_inr": float(night["allocated_store_night_cost_inr"].sum()),
            "night_calendar_cost_inr": float(night_costs),
        })
    return pd.DataFrame(rows)


@st.cache_data(show_spinner="Building customer behaviour views from cleaned orders…", max_entries=4)
def customer_behavior(filters: dict) -> dict[str, pd.DataFrame]:
    orders = filter_orders(load_order_economics(), filters)
    customers = load_customer_dimensions()
    if filters["city"] != "All cities":
        customers = customers.loc[customers["city"] == filters["city"]]
    if filters["experiment_group"] != "Both groups":
        customers = customers.loc[customers["experiment_group"] == filters["experiment_group"]]
    connection = duckdb.connect(database=":memory:")
    try:
        connection.register("orders", orders)
        connection.register("customers", customers)
        users = connection.execute("""
            SELECT c.customer_id, c.city, c.signup_date, c.experiment_group,
                   COUNT(o.order_id) AS total_orders,
                   COUNT(o.order_id) FILTER (WHERE o.daypart = 'night') AS night_orders,
                   COUNT(o.order_id) FILTER (WHERE o.daypart = 'day') AS day_orders,
                   COUNT(DISTINCT o.cohort_date_ist) FILTER (WHERE o.daypart = 'night') AS night_order_dates,
                   COUNT(DISTINCT o.cohort_date_ist) FILTER (WHERE o.daypart = 'day') AS day_order_dates
            FROM customers c LEFT JOIN orders o USING (customer_id)
            GROUP BY c.customer_id, c.city, c.signup_date, c.experiment_group
        """).df()
        weekly = connection.execute("""
            SELECT CAST(FLOOR(DATE_DIFF('day', DATE '2026-09-28', cohort_date_ist) / 7) + 1 AS INTEGER) AS week_number,
                   COUNT(DISTINCT customer_id) AS active_customers,
                   COUNT(*) AS delivered_orders,
                   COUNT(*) FILTER (WHERE daypart = 'night') AS night_orders,
                   COUNT(*) FILTER (WHERE daypart = 'day') AS day_orders
            FROM orders GROUP BY 1 ORDER BY 1
        """).df()
        weekly_users = connection.execute("""
            SELECT DISTINCT customer_id,
                   CAST(FLOOR(DATE_DIFF('day', DATE '2026-09-28', cohort_date_ist) / 7) + 1 AS INTEGER) AS week_number
            FROM orders
        """).df()
        hourly = connection.execute("""
            SELECT hour_ist, CASE WHEN hour_ist < 4 THEN 'Night' ELSE 'Day' END AS daypart,
                   COUNT(*) AS delivered_orders, COUNT(DISTINCT customer_id) AS active_customers
            FROM orders GROUP BY 1 ORDER BY 1
        """).df()
    finally:
        connection.close()
    users["signup_cohort"] = pd.to_datetime(users["signup_date"]).dt.strftime("%Y-%m")
    cohorts = users.groupby("signup_cohort", as_index=False).agg(
        assigned_customers=("customer_id", "count"), active_customers=("total_orders", lambda s: int((s > 0).sum())),
        night_customers=("night_orders", lambda s: int((s > 0).sum())), orders=("total_orders", "sum"),
        night_orders=("night_orders", "sum"), day_orders=("day_orders", "sum"))
    cohorts["active_rate_pct"] = 100 * cohorts["active_customers"] / cohorts["assigned_customers"].replace(0, pd.NA)
    cohorts["orders_per_customer"] = cohorts["orders"] / cohorts["assigned_customers"].replace(0, pd.NA)
    cohorts["night_customer_share_pct"] = 100 * cohorts["night_customers"] / cohorts["assigned_customers"].replace(0, pd.NA)
    users["frequency_bucket"] = pd.cut(users["total_orders"], bins=[-1, 0, 1, 2, 3, 5, float("inf")],
                                        labels=["0", "1", "2", "3", "4–5", "6+"])
    frequency = users.groupby("frequency_bucket", observed=False, as_index=False).agg(customers=("customer_id", "count"))
    night_users = users.loc[users["night_orders"] > 0]
    night_behavior = pd.DataFrame([{
        "night_customers": len(night_users),
        "night_customers_with_day_orders": int((night_users["day_orders"] > 0).sum()),
        "day_active_share_pct": 100 * float((night_users["day_orders"] > 0).mean()) if len(night_users) else None,
        "day_orders_per_night_customer": float(night_users["day_orders"].mean()) if len(night_users) else None,
        "night_orders_per_night_customer": float(night_users["night_orders"].mean()) if len(night_users) else None,
        "night_repeat_rate_pct": 100 * float((night_users["night_orders"] >= 2).mean()) if len(night_users) else None,
    }])
    if not weekly.empty:
        first_week = int(weekly["week_number"].min())
        cohort = set(weekly_users.loc[weekly_users["week_number"] == first_week, "customer_id"])
        base = len(cohort)
        retained = weekly_users.groupby("week_number")["customer_id"].agg(lambda ids: len(cohort.intersection(ids)))
        weekly["retention_from_first_selected_week_pct"] = weekly["week_number"].map(lambda w: 100 * retained.get(w, 0) / base if base else pd.NA)
        weekly["week_label"] = "W" + weekly["week_number"].astype(str)
    return {"users": users, "weekly": weekly, "hourly": hourly, "cohorts": cohorts,
            "frequency": frequency, "night_behavior": night_behavior}

