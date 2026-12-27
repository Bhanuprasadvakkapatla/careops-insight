# Metric and forecast guide

All amounts are synthetic US dollars. Calculate totals after dimension filtering. Sum supply expense across categories before joining to monthly operations at period × location × service line × cost center. Each category covers all cases in its cell, so the all-category denominator is patient volume counted once. Within one category use the sum of cases supported. Divide totals after aggregation. An absent or nonpositive denominator makes a ratio unavailable.

| Measure | Calculation | Interpretation |
|---|---|---|
| Total expense | Labor + other operating costs + supply expense | Operating spend |
| Contribution margin | Net revenue + recovery − total expense | Simplified surplus, including fixed costs |
| Contribution margin rate | Contribution margin ÷ (net revenue + recovery) | Fraction of receipts |
| EBITDA proxy | Same as contribution margin | Real EBITDA would require organization-specific definitions and accounting adjustments |
| Expense per case | Total expense ÷ patient volume | USD per case |
| Supply expense per case | Supply spend ÷ cases supported | USD per case |
| Units per case | Units used ÷ cases supported | Within a single category |
| Revenue variance | Net revenue − revenue budget | Positive is favorable |
| Expense variance | Total expense − full expense budget | Positive is unfavorable |
| Supply variance | Supply expense − supply budget | Component of expense variance |
| Nonsupply variance | Expense variance − supply variance | Combined labor and other expense gap |
| Variance rate | Variance ÷ corresponding budget | Fraction, displayed as percentage when multiplied by 100 |

The full expense budget already contains the supply budget. Dollar gaps round to cents. Expense components describe the gap arithmetically and do not establish causes.

## Supply checks

For each category compare the month's spend per case and units per case to their respective pooled values over the immediately preceding three calendar months. A reading strictly above 110% of a positive baseline is flagged. The threshold column uses the metric's units. A missing month or invalid pooled denominator suppresses comparison. Analysts should check case mix and contract pricing before taking action. A spike in spend without a spike in utilization is a prompt to inspect price, not proof of a pricing change.

## Six-month outlook

The model needs at least 18 consecutive months. For each of volume, net revenue, recovery, supply expense, labor and other expense, take the corresponding month one year ago. Multiply by the sum of the latest three months divided by the sum of those same three months one year earlier. Use a multiplier of one if the historical denominator is nonpositive. Recompute total expense and margins from projected components. Volume is an expectation and may be fractional.

Reserve the final three months as a single chronological holdout. Predict all three from the same earlier cutoff, comparing the scaled model to unchanged year-ago values. MAE is average absolute error in the measured units. WAPE is sum of absolute errors divided by sum of absolute observed values, unavailable if the latter is zero. Refit using all history for the displayed baseline. The model does not automatically switch to the comparator when it scores better. This small backtest does not measure six-month reliability. Exceptional events in either comparison quarter can distort the scale factor.

## Scenario assumptions

Inputs use percentage points. Growth applies once to every forecast month without compounding. The optional facility ramp adds 5 percentage points of demand in its first month, 10 in its second and 15 thereafter. Month zero disables it. Add this increment to volume growth. Apply the resulting factor to volume, revenue, recovery and supplies, holding unit rates constant before any separate supply price adjustment. Multiply supplies again by the supply cost factor. Apply the operating growth factor to labor and other expenses independently of demand. No capital, staffing constraints, capacity limits or fixed opening charges are modeled.

Run `python -m pytest tests/test_analytics.py -q` from the project root to exercise aggregation, missing denominators, thresholds, holdout isolation, forecast refitting, scenario arithmetic and history gaps.
