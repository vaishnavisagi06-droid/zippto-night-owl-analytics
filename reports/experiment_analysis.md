# Zippto Night Owl experiment analysis

**Assignment-period comparison:** 2026-09-28 through 2026-11-22 (end exclusive). All 42,000 assigned users are included, including users with zero orders.

## Interpretation and randomisation status

Assignments are unique and cover 42,000 customers; treatment has 21,098 and control has 20,902. Maximum absolute baseline SMD is 0.031 (0.10 review threshold).

The supplied files contain an assignment label and assignment date, but no randomisation algorithm, allocation log, exposure/redeeming status, or interference information. Baseline balance is evidence about observed covariates only; it does not prove assignment was random. Results are reported as treatment-assignment contrasts. A causal interpretation is conditional on the assignment process having been random and implementation being valid.

## Randomisation and baseline checks

Assignment date(s): 2026-09-28. Duplicate assignments: 0. Assignment IDs missing from customers: 0. Customer records without an assignment: 0.

Baseline period: 2026-08-03 through 2026-09-27 inclusive (56 days available in the cleaned source). A user with no delivered order recorded in this observed period is assigned zero baseline orders; history before 2026-08-03 is unavailable.

| Baseline characteristic | Treatment mean | Control mean | SMD (T−C) | Flag |
|---|---:|---:|---:|---|
| account tenure at assignment (days) | 253.6172 | 256.5688 | -0.0255 | No |
| customer city = Bengaluru | 0.3439 | 0.3406 | 0.0069 | No |
| customer city = Gurugram | 0.1767 | 0.1817 | -0.0129 | No |
| customer city = Hyderabad | 0.1767 | 0.1785 | -0.0048 | No |
| customer city = Mumbai | 0.3027 | 0.2992 | 0.0077 | No |
| pre-launch any delivered order | 0.8682 | 0.8577 | 0.0306 | No |
| pre-launch delivered orders per assigned user | 3.4076 | 3.4141 | -0.0021 | No |
| pre-launch gross GMV per assigned user (INR) | 1961.7794 | 1972.9106 | -0.0061 | No |
| pre-launch night delivered orders per assigned user | 0.0000 | 0.0000 | NA (zero pooled variance) | No |

SMD ≥ 0.10 is used as a descriptive imbalance flag, not as a pass/fail test. Customer data contain city and signup date only; demographics and other potential prognostic variables are unavailable.

## Statistical method

The independent sampling unit is the assigned customer. Binary night conversion uses a pooled two-proportion z test and Newcombe-Wilson 95% CI for the absolute difference. All other primary outcomes use nonparametric customer-level bootstrap resampling, preserving each user's repeated order history and ratio numerators/denominators. Bootstrap replicates: 10,000; fixed seed: 20261222.

P-values for bootstrap metrics use the centered bootstrap distribution. Primary metric p-values are unadjusted and Holm-adjusted across the 10 requested metrics. Weekly repeated-measure inference resamples customers within assigned group while preserving each user's entire eight-week vector. Weekly p-values are exploratory and not adjusted for the many weekly comparisons. The experiment materials do not identify a pre-specified primary endpoint, so no single metric is elevated post hoc.

A 95% interval excluding zero is evidence against a zero difference under the stated assignment and inference assumptions. Statistical significance does not by itself establish commercial importance or causality.

## Primary and requested metrics

For percentage outcomes, the absolute effect and CI are in percentage points. Relative lift is `(treatment / control − 1) × 100`.

| Metric | Treatment | Control | Absolute effect (95% CI) | Relative lift (95% CI) | p | Holm p |
|---|---:|---:|---:|---:|---:|---:|
| Night conversion (% of assigned users) | 21.5281 | 21.1750 | 0.3531 [-0.4308, 1.1368] | 1.668% [-1.962%, 5.465%] | 0.3773 | 1.0000 |
| Night orders per assigned user (orders/user) | 0.7467 | 0.6501 | 0.0966 [0.0674, 0.1258] | 14.855% [10.172%, 19.763%] | <0.0001 | 0.0010 |
| Day orders per assigned user (orders/user) | 3.4539 | 3.4213 | 0.0326 [-0.0268, 0.0914] | 0.954% [-0.776%, 2.691%] | 0.2778 | 1.0000 |
| Total orders per assigned user (orders/user) | 4.2006 | 4.0714 | 0.1292 [0.0640, 0.1953] | 3.173% [1.564%, 4.839%] | 0.0003 | 0.0015 |
| Average order value (INR/order) | 558.5882 | 558.1477 | 0.4405 [-2.1254, 2.9655] | 0.079% [-0.380%, 0.533%] | 0.7339 | 1.0000 |
| GMV per assigned user (INR/user) | 2,346.4252 | 2,272.4585 | 73.9667 [36.3562, 112.4202] | 3.255% [1.587%, 4.993%] | 0.0002 | 0.0012 |
| Contribution margin per assigned user (INR/user) | 301.9674 | 316.4138 | -14.4464 [-20.4744, -8.3216] | -4.566% [-6.416%, -2.651%] | <0.0001 | 0.0010 |
| Contribution margin per order (INR/order) | 71.8861 | 77.7157 | -5.8295 [-6.7961, -4.8675] | -7.501% [-8.702%, -6.294%] | <0.0001 | 0.0010 |
| Refund rate (% of GMV) | 1.9382 | 1.9438 | -0.0055 [-0.1238, 0.1154] | -0.285% [-6.166%, 6.141%] | 0.9295 | 1.0000 |
| Night repeat rate (% of night customers) | 88.1110 | 83.2580 | 4.8529 [3.4113, 6.3100] | 5.829% [4.059%, 7.650%] | <0.0001 | 0.0010 |

Night repeat rate is the percentage of night-active customers with at least two night orders. Refund rate is absolute linked refund GMV divided by delivered GMV, assigned by the parent order's daypart. AOV uses gross delivered GMV and all delivered orders; refunds are reported separately and reduce contribution through the validated recognized-revenue formula.

## Weekly novelty analysis

Weekly windows are seven-day blocks beginning 2026-09-28. Each weekly rate uses every assigned user in its group as denominator, including users with zero orders in that week.

| Week | Treatment orders/user | Control orders/user | Lift (95% cluster-bootstrap CI) | Treatment conversion | Control conversion | Treatment CM/user (INR) | Control CM/user (INR) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0.10840 | 0.07937 | 36.57% [26.67%, 47.12%] | 8.57% | 6.61% | 37.78 | 39.86 |
| 2 | 0.10034 | 0.07889 | 27.19% [18.23%, 37.08%] | 8.14% | 6.75% | 37.62 | 40.30 |
| 3 | 0.09536 | 0.08511 | 12.05% [4.19%, 20.45%] | 7.67% | 7.09% | 37.90 | 40.00 |
| 4 | 0.09044 | 0.07904 | 14.42% [6.20%, 23.15%] | 7.48% | 6.75% | 38.03 | 39.10 |
| 5 | 0.08830 | 0.08014 | 10.19% [2.31%, 18.92%] | 7.31% | 6.78% | 37.57 | 38.56 |
| 6 | 0.09167 | 0.08148 | 12.51% [4.48%, 21.14%] | 7.54% | 6.89% | 37.62 | 39.82 |
| 7 | 0.08797 | 0.08186 | 7.47% [-0.55%, 15.73%] | 7.19% | 6.77% | 38.20 | 39.18 |
| 8 | 0.08423 | 0.08425 | -0.03% [-7.31%, 7.78%] | 6.92% | 7.17% | 37.25 | 39.60 |

Weekly absolute order-rate effect trend: -0.00337 orders/user/week (95% customer-bootstrap CI -0.00427, -0.00249; p=<0.0001): **declining**.
Week 1 minus the mean effect in weeks 2–8: 0.01938 orders/user (95% CI 0.01293, 0.02578; p=<0.0001): **week 1 effect is significantly larger than weeks 2–8**.
The point effect is positive in 7 of 8 weeks. Interpret the week-one contrast and slope as exploratory repeated-measure diagnostics, not a separately pre-registered test.

## Commercial impact

Incremental figures below scale the treatment-minus-control per-assigned-user contrast to the treatment arm's assigned-user count. They are assignment-based contrasts, conditional on valid randomisation, not a causal profit forecast.

| Commercial measure | Estimate for treatment-sized population | 95% customer-bootstrap CI | Interpretation |
|---|---:|---:|---|
| Incremental night orders | 2037.57 orders | [1421.48, 2654.07] orders | Treatment rate less control rate × treatment users. |
| Incremental day orders | 688.43 orders | [-564.45, 1928.23] orders | Positive indicates daytime spillover; negative indicates cannibalisation. |
| Incremental total orders | 2726.00 orders | [1350.73, 4120.97] orders | Day plus night order-rate difference scaled to treatment users. |
| Incremental discounts | 31555.41 INR | [5459.81, 57888.10] INR | Additional delivered-order discounts implied by the per-user contrast; already reflected in margin. |
| Incremental night discounts | 18449.39 INR | [8169.29, 29122.62] INR | Night-order discount contrast; already reflected in margin. |
| Incremental total contribution | -304789.75 INR | [-431968.82, -175568.95] INR | All-day contribution difference scaled to treatment users. |
| Incremental night contribution | -409887.32 INR | [-439067.51, -380324.93] INR | Night contribution difference scaled to treatment users. |
| Incremental day contribution | 105097.57 INR | [-19173.75, 231601.98] INR | Day contribution difference scaled to treatment users. |

Contribution margin per assigned user includes night and day orders. Discounts are already incorporated in recognized net revenue and contribution; incremental discount spend is shown separately as a diagnostic, not subtracted again from contribution.

## Limitations

- The assignment file has one assignment date per user but no randomization method, strata, treatment exposure, delivery-fee redemption, or adherence field. Baseline SMDs cannot validate the allocation mechanism or rule out post-assignment interference.
- Available baseline covariates are customer city, signup date, and delivered-order history during the observed 56-day pre-launch period. Other demographics and earlier ordering history are unavailable.
- No experiment power or sample-size plan or pre-specified primary endpoint was supplied. Ten metric tests use Holm adjustment; weekly novelty comparisons remain exploratory.
- The contribution analysis uses the validated full fixed night-store cost ledger. It assumes the current 16 enabled stores and INR 2,300/store-night schedule apply equally to both assigned groups; cost changes caused by capacity or treatment exposure are not recorded.
- Bootstrap intervals quantify customer-sampling uncertainty under the assigned-group comparison. They do not repair assignment bias, missing exposure data, or unmeasured interference.

## Reproducibility

Run `.venv/bin/python src/experimentation/experiment_pipeline.py`. The analysis uses 10,000 customer bootstrap resamples with fixed seeds; source and code hashes, seed, dependencies, randomization checks, and output files are recorded in `reports/experiment_lineage.json`.
