# Known Limitations — Zippto Night Owl

This file records limits that affect interpretation, user experience or deployment. It does not change validated calculations.

## Data and interpretation

- **Assignment-group comparison is not established as causal.** The assignment file gives group labels and assignment dates, but not the randomisation protocol, treatment exposure or adherence evidence. Treatment/control contrasts should remain descriptive until those are confirmed.
- **Night Network geography is schematic.** The supplied sources contain no store/customer coordinates, GPS traces or route geometry. Store nodes use real store IDs and order-derived activity; links and landmark positions are illustrative. They must not be read as destinations, roads, distances or actual delivery routes.
- **Landmarks are code-built illustrative reconstructions.** They are contextual visual references, not official survey-accurate models and do not imply business operations at landmark sites.
- **Timezone-naive app timestamps use the approved IST assumption.** This is supported by cross-source duplicate matching and is documented in the cleaning audit, but it remains an evidence-based assumption. Original timestamp strings and provenance are retained.
- **Reporting scopes differ by metric.** Delivered-order count Q1 spans the full 16-week reporting window. Most margin, city and experiment metrics use the since-launch window. Narrow dashboard filters can therefore show values that differ from all-city headline figures without indicating a calculation defect.
- **The dataset has zero zero-order store-nights.** The enabled-store × night-start calendar is complete at 896 rows (16 stores × 56 nights), but each row has at least one observed order. No zero-order night cost is present in these data; cost allocation still carries the complete calendar.

## User experience and 3D interaction

- The latest live scene was visually inspected at a 1280 × 720 desktop-sized viewport after improving ground/background contrast, landmark materials, focus framing and panel placement. Mobile and tablet CSS breakpoints are covered in tests, but the current build was not visually inspected at actual 520 px and 900 px viewport widths.
- City-tab and hour-button behavior was exercised live. Pointer-based store/landmark selection, drag suppression, touch handling, camera pan/zoom toggles and focus/reset hooks are now in the scene and covered by source-contract tests; direct canvas pointer gestures were not confirmed in a real browser session.
- Three.js r128 is fetched from jsDelivr. WebGL or CDN restrictions can prevent the 3D scene from rendering; the page contains a fallback message, but a hosted CDN/WebGL failure was not simulated in this audit.
- Browser rendering and mobile layout may vary by device GPU, available WebGL implementation, browser security settings and screen dimensions.

## Data exposure and deployment

- The checkout includes raw source files, processed row-level records and an 8.7 MB compressed archive whose contents expand to approximately 39 MB. The data include customer/order identifiers, assignment group, city, timestamps and business/financial attributes. A header inspection found no email or phone columns, and source/config credential scanning found no apparent secrets. This does not establish permission to publish the data.
- Keep the repository private until data owners explicitly approve publication or the row-level data are removed/replaced through an approved process. The public-release review must include the archive as well as the `data/` directories.
- Local execution and HTTP response were tested. No public Streamlit Community Cloud or other hosted deployment was attempted; cold-start time, memory/disk limits, outbound CDN access and hosted file permissions remain unverified.
- Current source and processed directories occupy roughly 38 MB and 163 MB respectively. Host-specific limits may require a data packaging/storage decision before deployment.
- The root `requirements.txt` and local dependency consistency check passed. Hosted builds against the pinned dependency versions remain untested.

## Audit coverage

- Automated tests: 26 passed, 0 failed on 22 December 2026. This includes two new Night Network interaction/responsive-contract tests. Streamlit bare-mode and invalid local `general.email` warnings were non-fatal.
- All seven dashboard pages opened in the running local app without an error state; AppTest also rendered every page.
- All four Night Network city tabs and a changed hour were verified in the browser at 1280 × 720. The available automation did not expose reliable 3D canvas pointer control; mobile/tablet visual QA and hosted deployment remain outstanding.
- No validated financial or statistical calculation was altered during this audit. The only fix was removal of the machine-specific root path from lineage metadata and its generator.
