from __future__ import annotations

import streamlit as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dashboard.pages import city_performance, customer_behaviour, data_quality, experiment_analysis, night_network, overview, unit_economics
from dashboard.utils.data import load_order_economics, load_reports, load_store_calendar
from dashboard.utils.filters import sidebar_controls
from dashboard.utils.data import ROOT as PROJECT_ROOT

st.set_page_config(page_title="Zippto Night Owl · Analytics", page_icon="🌙", layout="wide", initial_sidebar_state="auto")


def _apply_css():
    css_path = PROJECT_ROOT / "dashboard/styles/main.css"
    st.markdown(f"<style>{css_path.read_text()}</style>", unsafe_allow_html=True)


def main():
    _apply_css()
    try:
        reports = load_reports()
        city_names = sorted(reports["city"]["city"].dropna().unique().tolist())
        page, filters = sidebar_controls(city_names)
        start, end = filters["date_range"]
        city_label = "All operating cities" if filters["city"] == "All cities" else filters["city"]
        st.markdown(
            f"<div class='topbar'><div><span class='topbar-brand'>ZIPTTO</span>&nbsp;&nbsp; / &nbsp;&nbsp;NIGHT OPERATIONS INTELLIGENCE</div>"
            f"<div class='topbar-right'><span class='topbar-period'>{start.strftime('%d %b')} – {end.strftime('%d %b %Y')} · IST&nbsp;&nbsp; / &nbsp;&nbsp;{city_label}</span>"
            "<span class='topbar-status'>VALIDATED HISTORICAL DATA</span></div></div>", unsafe_allow_html=True,
        )
        if page == "Experiment Lab":
            experiment_analysis.render(reports, filters)
        elif page == "Night Network":
            orders = load_order_economics()
            night_network.render(orders, filters)
        elif page == "Data Quality":
            data_quality.render(reports, load_store_calendar())
        else:
            orders = load_order_economics()
            from dashboard.utils.data import filter_orders
            scoped = filter_orders(orders, filters)
            calendar = load_store_calendar()
            start, end = filters["date_range"]
            calendar = calendar.loc[calendar["night_start_date_ist"].dt.date.between(start, end)]
            if filters["city"] != "All cities":
                calendar = calendar.loc[calendar["city"] == filters["city"]]
            if filters["weeks"]:
                weeks = ((calendar["night_start_date_ist"] - __import__("pandas").Timestamp("2026-09-28")).dt.days // 7) + 1
                calendar = calendar.loc[weeks.isin(filters["weeks"])]
            if page == "Executive Overview":
                overview.render(reports, scoped, calendar, filters)
            elif page == "Unit Economics":
                unit_economics.render(reports, scoped, load_store_calendar(), filters)
            elif page == "City Intelligence":
                city_performance.render(reports, scoped, load_store_calendar(), filters)
            elif page == "Customer Behaviour":
                customer_behaviour.render(reports, filters)
    except FileNotFoundError as exc:
        st.error("A required validated report or dataset is missing.")
        with st.expander("Technical detail"):
            st.code(str(exc))
    except Exception as exc:
        st.error("The dashboard could not load this view. No metric was substituted with a fallback value.")
        with st.expander("Technical detail"):
            st.exception(exc)


if __name__ == "__main__":
    main()
