# CareOps Insight

A hospital operations analyst needs to explain which services exceeded budget, where supply spending changed and how volume assumptions affect the next six months. This local Streamlit application follows that investigation from source checks to a reviewed leadership brief.

All figures are simulated. This independent portfolio project uses no patient records, hospital systems, market benchmarks or external models. It offers no clinical guidance and cannot change staffing, budgets or orders.

![Executive dashboard](docs/overview.png)

## Start locally

Use Python 3.11 or 3.12 with venv and internet for the initial package installation. From the extracted careops directory on macOS or Linux run `sh run.sh`. Open http://127.0.0.1:8501 and stop with Ctrl+C. The script creates a virtual environment, rebuilds the synthetic database and launches the app.

Alternatively, in an activated Python environment on any platform run

```sh
python -m pip install -r requirements.txt
python generate.py
python -m pytest -q
python -m streamlit run app.py --server.address=127.0.0.1
```

Docker option

```sh
docker build -t careops .
docker run --rm -p 127.0.0.1:8501:8501 careops
```

## Walkthrough

1. Keep December 2026 and three months. Select North Campus. Compare operating expense to the full expense budget.
2. Open Service lines. Inspect Surgery in the monthly table and download the CSV. Positive expense gaps mean overspending.
3. Select Surgery and six months. In Supply & quality, compare Surgical kits before and after October. The generator raised the unit price by 65%. The November CC-X warning shows a simulated source mapping exception retained in totals.
4. Restore All service lines and three months. Open Analyst & brief and inspect the first question. Surgery exceeds budget by $481,325.28, including $474,598.86 in supply variance. That split is arithmetic evidence, not proof of causality.
5. In Forecast & scenarios try 5% more volume with unchanged supply price per case. Compare plans and review the backtest. History uses all months through the selected end, with the same dimensional filters.
6. Return to Analyst & brief. Read the [sample draft](outputs/sample_leadership_brief.md). The in-app Markdown download requires explicit review of the current draft. The brief uses the baseline forecast. Review is session-local and provides no permanent approval record.

![Scenario workspace](docs/forecast.png)

## Architecture and limits

The seeded Python generator validates SQLite tables before replacing the local database. SQLite constraints and Python checks enforce schema and reconciliation without a separate schema framework. A read-only query layer selects approved dimensions. The facts view aggregates supply dollars before joining operations. Python metrics feed Pandas tables, Plotly charts, forecasts and five local question templates. No prompt is sent externally. Unknown intents are declined. The templates rank services within the filter settings and cannot perform arbitrary analysis.

See the [data dictionary](docs/data_dictionary.md), [validation results](docs/validation.txt) and [metric and forecast methods](docs/analytics.md). EBITDA proxy equals contribution margin in this simulation. Real accounting requires additional adjustments.

On the all-site October–December 2026 holdout, scaled seasonal WAPE was 1.46% for volume and 4.18% for expense, versus seasonal naive errors of 3.26% and 8.59%. Margin error rose to 33.35% from 21.87%. A single three-month holdout provides limited evidence. Scenario assumptions are illustrative.

This demonstration has no authentication or production data controls. Keep it local and use only the generated dataset.
