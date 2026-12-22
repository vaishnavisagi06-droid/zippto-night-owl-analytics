# CFO report final QA

**Status: ready for submission**  
**Reviewed:** 22 December 2026  
**Deliverables:** `Zippto_Night_Owl_CFO_Report.pdf` and `Zippto_Night_Owl_CFO_Report.docx`

## Scope and changes

The existing consulting-style layout was retained. The report now labels ₹558.37 as **Gross GMV per delivered order** and labels the experiment comparison as **Gross GMV / order**. The methodology distinguishes gross GMV, net GMV and gross GMV per delivered order:

`₹97,003,805.44 gross delivered GMV − ₹1,882,781.03 signed linked refund adjustment = ₹95,121,024.41 net GMV`

Gross GMV per delivered order is gross delivered GMV divided by delivered orders. It is not net GMV per order. Existing validated calculations were not changed.

Spacing was adjusted on the strategy and limitations pages with short, evidence-based operating and interpretation callouts. Text size and the established navy/green design were preserved.

## Financial and experiment reconciliations

| Check | Reconciliation | Result |
|---|---|---|
| City net GMV | Bengaluru ₹32,123,771.74 + Mumbai ₹29,164,027.49 + Gurugram ₹17,017,372.66 + Hyderabad ₹16,815,852.52 = ₹95,121,024.41 | Pass |
| Night contribution by city | −₹47,252.86 − ₹110,717.87 − ₹280,221.90 − ₹276,700.42 = −₹714,893.05 (rounded CSV values) | Pass |
| Night and day contribution | Night −₹714,893.05; day ₹13,699,481.55; agrees with answer table and financial methodology review | Pass |
| Store-night costs | 16 enabled stores × 56 nights = 896 records; 896 × ₹2,300 = ₹2,060,800. Calendar and city totals agree; zero zero-order nights | Pass |
| Refund linkage and adjustment | 10,128 refund rows all match delivered parents; 10,005 distinct retained refund events after 123 duplicate-ID groups; since-launch signed refund adjustment −₹1,882,781.03 | Pass |
| Refund financial treatment | Signed linked refund GMV enters net GMV and the recognised revenue formula once. Financial review confirms retained refund discounts and fees are zero; no second post-revenue deduction is made. | Pass |
| Daypart orders | 29,343 night + 144,383 day = 173,726 since-launch delivered orders | Pass |
| Experiment users | 21,098 treatment + 20,902 control = 42,000 assigned users, including zero-order users | Pass |
| Experiment primary figures | Night orders/user 0.7467 vs 0.6501; lift +14.855%; gross GMV/order ₹558.59 vs ₹558.15; contribution/user ₹301.9674 vs ₹316.4138 | Pass |
| Weekly experiment rows | Eight weeks; 15,754 treatment and 13,589 control night orders in total | Pass |

The experiment remains described as an assignment-group contrast, not proven causal impact. The report retains its confidence intervals, raw p-values, Holm-adjusted p-values and 10,000-resample bootstrap description from validated outputs.

## Render and proofread

- Regenerated the editable DOCX and PDF from the report-generation source.
- Confirmed the PDF contains 12 pages and visually inspected every rendered page at full resolution.
- Checked chart labels, table columns, currency symbols, negative values, percentage signs and date boundaries. No clipped content or missing labels were observed.
- Confirmed page numbers run from 1 to 12 and the standard header/footer are present.
- Confirmed the corrected gross GMV labels appear in the business KPI and experiment table; no user-facing “Average order value” label remains.
- Checked that the output uses aggregate data only and includes no customer-level rows or identifiers.
- Report-generation reconciliation assertions and 13 independent source-output checks passed.

## Remaining limitations

The document retains the previously documented analytical limitations: missing experiment allocation and exposure/adherence details; possible customer interference; unavailable precise route/geographic data; historical data window; and the evidence-based IST interpretation for timezone-naive app timestamps. These are disclosed in the report and do not block submission as a historical aggregate analysis.

**Conclusion:** the PDF and editable DOCX are consistent with validated outputs, visually reviewed, and ready for submission.
