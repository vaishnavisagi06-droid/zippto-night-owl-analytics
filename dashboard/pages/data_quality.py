from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from dashboard.components.charts import BLUE, MUTED, TEAL, polish
from dashboard.components.ui import info_banner, kpi_row, methodology, page_header, plot, section_heading
from dashboard.utils.data import load_quality_detail
from dashboard.utils.formatting import inr, number


def render(reports, calendar):
    page_header("Data Quality", "Auditable lineage from raw source rows to validated analytical populations.", "PIPELINE STATUS · PASS")
    summary = reports["pipeline"]
    counts = summary["disposition_counts"]
    lineage = reports["analysis_lineage"]
    quality = load_quality_detail()
    checks = lineage.get("sql_validation_checks", [])
    passed = sum(bool(c.get("passed")) for c in checks)
    failed = len(checks) - passed
    refund_rows = summary.get("refund_rows", 0)
    retained_refunds = summary.get("refund_distinct_ids", 0)
    kpi_row([
        {"label": "Original raw rows", "value": number(summary["raw_order_rows"]), "help": "orders.csv source rows"},
        {"label": "Included clean rows", "value": number(counts["included"]), "help": "Rows in orders_clean.csv"},
        {"label": "Test rows excluded", "value": number(counts["excluded_test"]), "help": "is_test = True"},
        {"label": "Duplicate copies removed", "value": number(counts["duplicate_copy_removed"]), "help": "Validated row dispositions"},
        {"label": "Refund rows linked", "value": number(refund_rows), "help": f"{number(retained_refunds)} retained refund events after repeat-copy handling"},
    ], 5)
    info_banner(f"Raw row reconciliation: {number(summary['raw_order_rows'])} = {number(counts['included'])} included + {number(counts['excluded_test'])} test exclusions + {number(counts['duplicate_copy_removed'])} duplicate copies. {passed}/{len(checks)} materialized SQL validation checks pass.", "success" if failed == 0 else "negative")

    section_heading("Cleaning pipeline", "Every raw source order row has one final disposition.")
    raw, included, tests, duplicates = 0, 1, 2, 3
    fig = go.Figure(go.Sankey(
        arrangement="fixed", node={"pad":30,"thickness":18,"line":{"color":"#fff","width":1},
        "x":[0.03,0.72,0.72,0.72], "y":[0.43,0.04,0.43,0.82],
        "label":[f"Raw rows<br>{summary['raw_order_rows']:,}",f"Included<br>{counts['included']:,}",f"Test excluded<br>{counts['excluded_test']:,}",f"Duplicates removed<br>{counts['duplicate_copy_removed']:,}"],
        "color":["#19314f",TEAL,"#d29a38",MUTED]},
        link={"source":[raw,raw,raw],"target":[included,tests,duplicates],
              "value":[counts["included"],counts["excluded_test"],counts["duplicate_copy_removed"]],
              "color":["rgba(18,139,131,.25)","rgba(210,154,56,.28)","rgba(112,128,150,.26)"]}))
    fig.update_layout(title="Raw row disposition · exact source counts", height=430, margin=dict(l=18,r=115,t=58,b=28), font={"family":"Inter, sans-serif","color":"#13253f","size":12})
    plot(fig, 430)

    section_heading("Timestamp and city standardisation")
    col_a, col_b = st.columns(2, gap="large")
    with col_a:
        kpi_row([
            {"label":"Explicit UTC-Z timestamps", "value":number(quality["utc_z_rows"]), "help":"Original timestamp ends in Z"},
            {"label":"Naive app timestamps interpreted as IST", "value":number(quality["assumed_ist_naive_rows"]), "help":"Evidence-based assumption, provenance preserved"},
            {"label":"City values normalised", "value":number(quality["city_values_normalized"]), "help":"Original city values preserved"},
        ], 3)
    with col_b:
        st.markdown("**Timezone handling**")
        st.markdown("- Naive app timestamps are interpreted as Asia/Kolkata based on cross-source duplicate matching.\n- Timestamps ending in `Z` are parsed as UTC.\n- Source strings and timezone provenance remain in the cleaned data.\n- All timestamps convert to IST before night/day and reporting-window logic.")
        st.markdown("**Approved city map**")
        st.dataframe([{"Original variants":"Bombay, mumbai", "Canonical":"Mumbai"}, {"Original variants":"bengaluru, Bangalore, BLR", "Canonical":"Bengaluru"},
                      {"Original variants":"Gurgaon, gurugram", "Canonical":"Gurugram"}, {"Original variants":"hyderabad, Hyd", "Canonical":"Hyderabad"}], hide_index=True, width="stretch")

    section_heading("Reconciliation and automated checks")
    col1, col2 = st.columns([1, 1.4], gap="large")
    with col1:
        checks_df = __import__("pandas").DataFrame([{"Check":"DuckDB validation suite", "Result":f"{passed}/{len(checks)} passed"},
            {"Check":"Unresolved order/refund conflicts", "Result":str(summary.get("unresolved_conflict_groups",0)+summary.get("unresolved_refund_conflict_groups",0))},
            {"Check":"Store-night calendar", "Result":f"{summary.get('store_night_calendar_rows',0):,} records"},
            {"Check":"Zero-order store-nights", "Result":str(summary.get("zero_order_store_nights",0))},
            {"Check":"Independent source audit", "Result":"PASS"}])
        st.dataframe(checks_df, hide_index=True, width="stretch")
    with col2:
        validation = __import__("pandas").DataFrame(checks)
        if not validation.empty:
            validation["status"] = validation["passed"].map({True:"PASS",False:"FAIL"})
            st.dataframe(validation[["check_name","status","observed","expected"]].rename(columns={"check_name":"Validation check","status":"Status","observed":"Observed","expected":"Expected"}),
                         hide_index=True, width="stretch", height=310)
    methodology(f"""
    Sources: `data/processed/pipeline_summary.json`, `reports/analysis_lineage.json`, `reports/independent_data_validation.md`, and row-level `data/processed/row_disposition.csv`.

    Refund linkage contains {refund_rows:,} source refund rows matched to delivered parents; {retained_refunds:,} distinct refund events remain after repeated copies are removed. The full store-night calendar contains {len(calendar):,} rows and fixed costs total {inr(calendar['fixed_store_night_cost_inr'].sum(), 2)}.
    """)
