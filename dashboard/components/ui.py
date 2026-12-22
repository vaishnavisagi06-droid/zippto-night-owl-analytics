from __future__ import annotations

import html

import streamlit as st


def page_header(title: str, subtitle: str, badge: str = "VALIDATED DATA") -> None:
    st.markdown(
        f"""<div class="page-heading"><div><div class="eyebrow">{html.escape(badge)}</div>
        <h1>{html.escape(title)}</h1><p>{html.escape(subtitle)}</p></div></div>""",
        unsafe_allow_html=True,
    )


def section_heading(title: str, description: str | None = None) -> None:
    st.markdown(f"<div class='section-heading'><h2>{html.escape(title)}</h2>" +
                (f"<p>{html.escape(description)}</p>" if description else "") + "</div>", unsafe_allow_html=True)


def kpi_row(items: list[dict], columns: int | None = None) -> None:
    if not items:
        return
    cols = st.columns(columns or len(items), gap="medium")
    for col, item in zip(cols, items):
        with col:
            delta = item.get("delta")
            delta_html = f"<div class='kpi-delta'>{html.escape(str(delta))}</div>" if delta else ""
            st.markdown(
                f"""<div class="kpi-card"><div class="kpi-label">{html.escape(item['label'])}</div>
                <div class="kpi-value">{html.escape(str(item['value']))}</div>{delta_html}
                <div class="kpi-help">{html.escape(item.get('help', ''))}</div></div>""",
                unsafe_allow_html=True,
            )


def info_banner(text: str, tone: str = "info") -> None:
    st.markdown(f"<div class='callout {tone}'>{html.escape(text)}</div>", unsafe_allow_html=True)


def methodology(text: str) -> None:
    with st.expander("Definitions & methodology"):
        st.markdown(text)


def plot(fig, height: int | None = None, key: str | None = None) -> None:
    if height:
        fig.update_layout(height=height)
    st.plotly_chart(fig, width="stretch", config={"responsive": True, "displaylogo": False}, key=key)

