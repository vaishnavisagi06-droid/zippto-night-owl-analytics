from __future__ import annotations

from datetime import date

import streamlit as st


WEEK_STARTS = [date(2026, 9, 28) + __import__("datetime").timedelta(days=7 * i) for i in range(8)]
HOUR_BANDS = {
    "All hours": (0, 23), "Night · 00–03": (0, 3), "Morning · 04–10": (4, 10),
    "Midday · 11–15": (11, 15), "Evening · 16–23": (16, 23),
}


def sidebar_controls(cities: list[str]) -> tuple[str, dict]:
    st.sidebar.markdown("<div class='brand'><div class='brand-mark'>Z</div><div><b>zippto</b><span>night owl</span></div></div>", unsafe_allow_html=True)
    st.sidebar.markdown("<div class='nav-caption'>WORKSPACE</div>", unsafe_allow_html=True)
    pages = ["Executive Overview", "Night Network", "Unit Economics", "City Intelligence", "Experiment Lab", "Customer Behaviour", "Data Quality"]
    page = st.sidebar.radio("Navigation", pages, label_visibility="collapsed", key="page_navigation")
    st.sidebar.markdown("<div class='side-divider'></div><div class='nav-caption'>GLOBAL FILTERS</div>", unsafe_allow_html=True)
    city = st.sidebar.selectbox("City", ["All cities", *cities], key="filter_city")
    date_range = st.sidebar.date_input("Reporting date range · IST", value=(date(2026, 9, 28), date(2026, 11, 22)),
                                       min_value=date(2026, 9, 28), max_value=date(2026, 11, 22), key="filter_date_range")
    if isinstance(date_range, tuple) and len(date_range) == 2:
        start, end = date_range
    else:
        start = end = date_range[0] if isinstance(date_range, tuple) else date_range
    weeks = st.sidebar.multiselect("Reporting week", list(range(1, 9)), default=list(range(1, 9)),
                                   format_func=lambda w: f"Week {w} · {WEEK_STARTS[w-1].strftime('%d %b')}", key="filter_weeks")
    hour_label = st.sidebar.selectbox("Hour band · IST", list(HOUR_BANDS), key="filter_hour_band")
    experiment_group = st.sidebar.selectbox("Experiment group", ["Both groups", "free_delivery", "control"], key="filter_experiment_group")
    daypart = st.sidebar.selectbox("Daypart", ["Both", "Night", "Day"], key="filter_daypart")
    st.sidebar.markdown("<div class='sidebar-foot'>Night window<br><strong>00:00–03:59 IST</strong><br><br>Validated through<br><strong>23 Nov 2026</strong></div>", unsafe_allow_html=True)
    filters = {"city": city, "date_range": (start, end), "weeks": weeks,
               "hour_range": HOUR_BANDS[hour_label], "hour_label": hour_label,
               "experiment_group": experiment_group, "daypart": daypart}
    return page, filters

