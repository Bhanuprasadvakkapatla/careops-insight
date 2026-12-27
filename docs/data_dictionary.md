# Synthetic data dictionary

Run `python generate.py` from the project root to replace data.db. Python builds the entire simulation in a temporary SQLite file and publishes it after checking integrity. Seed 628 and a fixed calendar keep runs repeatable. Every amount is invented and in USD. Prices and volumes do not represent market rates or any actual hospital.

## Tables and units

- **budget_periods** has one period (YYYY-MM) per month from January 2024 to December 2026. Each period has an actual and a budget at every operating key.
- **locations**, **service_lines**, **cost_centers** and **supply_categories** each map a unique singular integer ID (for example location_id) to a unique name. All are active throughout the simulation. There are 3 sites, 5 services, 8 centers and 10 categories.
- **monthly_operations** has one row per period, location_id, service_line_id and cost_center_id (4,320 rows). Each patient_volume is the number of cases assigned exclusively to this key, not a distinct person count. net_revenue excludes recovery_amount, which is modeled as a separate reimbursement. labor_expense includes fixed and volume-dependent costs. other_operating_expense excludes labor and supplies. budget_revenue is planned net revenue. budget_expense includes labor, other costs and budget_supply_expense. The latter is a breakout only.
- **supply_usage** adds supply_category_id to that key (43,200 rows). units_used counts category-specific units. unit_cost is the cost of one unit. supply_expense equals their product rounded to cents. Each category serves the full case population. cases_supported repeats the same patient_volume across categories, so sum this field only within a single category. For multiple categories use the corresponding operating volume once.
- **facts** aggregates supply dollars to each operating key before joining to monthly_operations. Sum financial measures and case counts from this view. Never join raw supply rows to operating rows for summation.
- **source_mapping** keeps the operating key, raw_code and resolved_id for auditing the cost center crosswalk. **quality** records check_name, status and detail at generation time. **metric_definitions** records metric_name, formula, units, interpretation and data_caveats.

## Events to explore

Planned cases follow a sinusoidal annual cycle and linear growth, with independent noise applied to simulated actuals. East Pavilion opens at 40% activity in January 2024 and gains six percentage points monthly until November. July through September 2026 multiply expected Cardiology cases by 1.18 and Medicine cases by 0.85. From October 2026, Surgical kits rise from $145 to $239.25 per unit across all locations. Surgery has the largest modeled consumption per case. November 2026 North Campus Surgery carries an unknown source code CC-X. The record remains in totals using the generator's known center 8 (Rehabilitation). This is a demonstration of a review queue. A real unresolved code would require a verified mapping.

## Validation

Primary keys enforce grain. Required fields, foreign keys, range checks, case agreement and full expected row counts protect joins. Supply expense, net revenue and budget expense must each reconcile to source within one cent. The expected mapping warning is visible. Other unexpected defects block publication. See [sample run](validation.txt).
