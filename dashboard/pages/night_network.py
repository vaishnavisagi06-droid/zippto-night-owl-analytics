from __future__ import annotations

import streamlit as st

from dashboard.components.night_network import CITY_SCENES, render_network


def render(orders, filters: dict) -> None:
    st.markdown("<div class='eyebrow'>NETWORK INTELLIGENCE</div>", unsafe_allow_html=True)
    st.markdown("# Night Network")
    st.markdown("Explore historical night demand across four schematic 3D city environments. Store activity and economics come from the validated order view.")
    initial = filters["city"] if filters["city"] in CITY_SCENES else "Bengaluru"

    # The in-scene city switch needs all four cities; city/date/week/assignment filters
    # remain applied, while the network's own hour timeline controls the 00:00–03:59 window.
    network_filters = dict(filters)
    network_filters.update({"city": "All cities", "hour_range": (0, 23), "daypart": "Both"})
    from dashboard.utils.data import filter_orders
    scoped = filter_orders(orders, network_filters)

    render_network(scoped, initial)
    st.caption("Use the city tabs inside the scene to switch environments. Click a store node or gold landmark ring to inspect it. Historical activity, not live tracking. Store nodes use real store IDs and order-derived sizes; connections are schematic and do not represent customer destinations, roads, GPS positions or actual delivery routes.")
    with st.expander("Network methodology and geographic coverage"):
        st.markdown(
            """
            **Observed inputs:** the validated cleaned order view, including store ID, city, IST order hour, GMV, refund-linked net GMV, delivery duration, rider cost and contribution. The store dimension supplies the enabled store IDs. The supplied files have no store/customer latitude or longitude, rider GPS traces, or route geometry.

            **Visual encoding:** every enabled store is a node. Its selected-hour marker size and tint use its observed order count for that city/hour. Store-level finance and delivery values use the current filtered order scope; night contribution uses the existing validated `contribution_inr` field. A neutral schematic dispatch hub and thin connections are visual scaffolding only. They do not encode route distance, destinations or journey volumes.

            **Landmarks:** procedural, low-poly architectural reconstructions are original code geometry based on publicly recognisable silhouettes (e.g. Vidhana Soudha's stepped civic mass and dome, Charminar's four minarets, and the Gateway's harbour arch). No downloaded 3D model, texture or third-party landmark asset is included. The landmarks are contextual references and do not indicate Zippto sites.
            """)

