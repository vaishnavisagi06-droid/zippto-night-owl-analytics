# Zippto Night Network validation

**Status:** Local scene startup and narrow-viewport city switching passed; geographic overlays remain intentionally schematic.  
**Application:** Streamlit at `http://127.0.0.1:8501`  
**Implementation:** `dashboard/components/night_network.py`, routed through `dashboard/pages/night_network.py`.

## What is shown

The Night Network renders four separate procedural Three.js scenes: Bengaluru (Karnataka), Mumbai (Maharashtra), Gurugram (Haryana), and Hyderabad (Telangana). Illustrative reconstructions include Vidhana Soudha, Bengaluru Palace, UB City-inspired towers; Gateway of India, Chhatrapati Shivaji Maharaj Terminus, and a Bandra–Worli Sea Link reference; Cyber Hub and a Millennium City commercial skyline; Charminar, Golconda Fort, and HITEC City towers. The geometry is original, lightweight, low-poly work, not an official or surveyed urban model.

The scene includes a perspective camera with OrbitControls rotate, pan and zoom, animated camera focus and reset, city/store/landmark selection, four hourly controls from 00:00 through 03:00 IST, and play/pause. Store markers use selected-hour order counts for size and colour. Small animated particles move on schematic hub-to-store curves and communicate activity only; they do not represent customer routes or vehicle movement.

## Geographic and operational evidence

The available raw store schema is `store_id, city, night_enabled`. Orders include store IDs but no coordinates. Customer records contain customer ID, city, and signup date; rider records contain rider ID and city. No supplied source contains latitude/longitude, customer destinations, rider GPS traces, or route geometry. The app labels the scene as illustrative and not geo-located. Store positions, the hub, and connections are visual scaffolding, not actual dispatch locations, roads, distances, or routes.

The store layer uses all **16 enabled stores**, with **4 per city**, from `data/raw/stores.csv`. Per-store and city-level values come from validated order economics; stores remain visible when filters leave them with no activity. Historical order scope follows the dashboard filters. City state updates the rendered scene, landmark text, stores, and operating statistics as a single selection; changing city clears city-specific store and landmark selections.

For the validated since-launch scope, city values reconcile to `reports/city_economics.csv`:

| City | Eligible delivered orders | Night orders | Night contribution (INR) | 00:00 orders |
| --- | ---: | ---: | ---: | ---: |
| Bengaluru | 58,749 | 10,070 | -47,252.86 | 4,223 |
| Mumbai | 53,326 | 8,973 | -110,717.87 | 3,807 |
| Gurugram | 31,009 | 5,239 | -280,221.90 | 2,118 |
| Hyderabad | 30,642 | 5,061 | -276,700.42 | 2,133 |

Night contribution sums to **INR -714,893.05**, matching the validated financial review. These are historical totals, not live tracking.

## Store-night allocation reconciliation

The processed calendar has **896 records = 16 enabled stores × 56 night-start dates**, from 28 September through 22 November 2026. It totals **INR 2,060,800** fixed store-night cost, or **INR 515,200 per city**, and contains **0 zero-order store-nights**, consistent with independent validation. The Network uses this existing allocation and does not recreate or alter it.

## Validation performed

- Opened the running local application and found a live JavaScript startup exception (`glass2 is not defined`) introduced in the tower geometry. Fixed the tower material reference and confirmed the live scene initializes.
- Visually inspected narrow-viewport screenshots of the Bengaluru, Mumbai, Gurugram, and Hyderabad scenes. City tabs updated to the corresponding landmark descriptions and city operational totals.
- Improved framing to a wider, more frontal camera angle and reduced bright exposure after inspecting the initial screenshots. The four landmarks are visible in the scene, though these lightweight reconstructions have limited architectural detail.
- Verified the selected-hour controls are present. Regression tests validate city-specific selection reset and landmark focus mappings. Live browser checks covered renderer startup and city tab switching; direct store picking and orbit/drag gesture interaction were not re-exercised in this final browser session.
- `.venv/bin/python -m unittest discover -s tests -v`: **24 tests passed**, including four Network-specific data, state, library, and disclosure tests.
- Inspected only the available narrow in-app browser. No separate desktop-width visual inspection or Streamlit Community Cloud deployment test was available.

## Runtime and limits

Three.js **0.128.0** and OrbitControls are loaded from pinned jsDelivr URLs. Geometry is procedural and lightweight, with pixel ratio capped and one city scene rendered at a time. WebGL and CDN access are needed; the rest of Streamlit remains available if WebGL initialization fails. The browser build is under the [Three.js r128 MIT license](https://github.com/mrdoob/three.js/blob/r128/LICENSE), recorded in `dashboard/THIRD_PARTY_NOTICES.md`.

The scene uses Streamlit's `st.iframe` API and trusted generated inline HTML. There are no map tiles or live GIS layers. Community Cloud deployment and external CDN/WebGL behavior remain unverified.
