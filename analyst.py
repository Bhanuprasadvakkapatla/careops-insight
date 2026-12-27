"""Read-only local analyst. Only precomputed, projected columns enter the response."""
from math import isfinite
import re

QUESTIONS = (
    "What drove the largest unfavorable expense variance this quarter?",
    "Which service line had the highest contribution margin?",
    "Which service line saw the largest revenue shortfall?",
    "Which service line had the highest supply expense per case?",
    "Which service line handled the most cases?",
)

# Each query ranks by its first column. Do not pass arbitrary prompts to SQL.
_FIELDS = (
    ("expense_variance", "total_expense", "budget_expense", "supply_variance", "nonsupply_variance"),
    ("contribution_margin", "net_revenue", "recovery_amount", "total_expense"),
    ("revenue_variance", "net_revenue", "budget_revenue"),
    ("supply_expense_per_case", "supply_expense", "patient_volume"),
    ("patient_volume",),
)
_NOTES = (
    "Expense variance = actual − full budget. Positive means overspend. Supply variance uses the supply component of that budget. The remainder combines labor and other expenses.",
    "Contribution margin = net revenue + recoveries − total expense, in dollars.",
    "Revenue variance = net revenue − budget revenue. A negative value indicates a shortfall.",
    "Supply expense / supported cases. All categories cover the same cases, counted once.",
    "Volume is the sum of reported cases across selected months and centers.",
)
_SCOPE = ("period", "location", "service_line", "cost_center")


def _scope(context):
    if not all(str(context.get(k) or "").strip() for k in _SCOPE):
        return ""
    return " · ".join(f"{k.replace('_', ' ').capitalize()} = {context[k]}" for k in _SCOPE)


def _valid(row, keys):
    return all(type(row.get(k)) in (int, float) and isfinite(row[k]) for k in keys)


def _money(value):
    return f"{'-' if value < 0 else ''}${abs(value):,.2f}"


def _intent(question):
    q = " ".join(question.lower().strip(" ?.\n").split()).replace("service-line", "service line")
    q = re.sub(r" (this quarter|for the selected period|this period)$", "", q)
    patterns = (
        r"(?:what drove the |which service line (?:had|has) the )?(?:largest|highest|biggest) (?:unfavorable expense variance|expense overrun|overspend)",
        r"(?:which service line (?:had|has) the )?(?:highest|largest) contribution margin",
        r"(?:which service line (?:saw|had|has) the )?(?:largest|biggest) revenue shortfall",
        r"(?:which service line (?:had|has) the )?(?:highest|largest) supply (?:expense|cost) per case",
        r"(?:which service line (?:handled|had|has) the )?(?:most cases|highest patient volume)",
    )
    return next((i for i, pattern in enumerate(patterns) if re.fullmatch(pattern, q)), None)


def answer(question, context, groups):
    """Return flat evidence, scoped notes and an explanation grounded in the same row."""
    scope = _scope(context)
    result = dict(text="Draft · Missing reporting filters or service-line records.", evidence=[],
                  notes=f"Synthetic data. {scope or 'Select all reporting filters.'}")
    i = _intent(question)
    if i is None:
        result["text"] = ("Draft · No approved query covers that request. Use the suggested questions "
                          "for expense, margin, revenue, supply cost or case volume. Set dates and locations in the filters.")
        return result
    if not scope or not groups:
        return result
    fields = _FIELDS[i]
    if not all(_valid(row, fields) for row in groups.values()):
        result["text"] = "Draft · Cannot rank all service lines. Missing or undefined values in " + ", ".join(fields) + "."
        return result
    rows = [dict(service_line=name, **{k: values[k] for k in fields})
            for name, values in sorted(groups.items())]
    rows.sort(key=lambda row: row[fields[0]], reverse=i != 2)
    first = rows[0]
    name, value = first["service_line"], first[fields[0]]
    if i == 0:
        text = (f"{name} was ${value:,.2f} over budget. Supply variance was {_money(first['supply_variance'])} "
                f"and labor plus other variance was {_money(first['nonsupply_variance'])}. "
                "These components explain the arithmetic. Causes require investigation."
                if value > 0 else "No service line exceeded its expense budget.")
    elif i == 1:
        text = f"{name} ranked first by contribution margin at {_money(value)}."
    elif i == 2:
        text = (f"{name} showed the largest revenue shortfall at {_money(-value)}."
                if value < 0 else "All service lines met or exceeded budgeted revenue.")
    elif i == 3:
        text = f"{name} had the highest supply expense per case at {_money(value)}."
    else:
        text = f"{name} led volume with {value:,.0f} cases."
    return dict(text="Draft · " + text, evidence=rows,
                notes=f"Synthetic data. {scope}. {_NOTES[i]} Ties list alphabetically. Source: filtered monthly operations and supply usage.")


def brief(context, groups, projection, reviewed=False):
    """Render a reviewable snapshot. The UI binds approval to the exact draft."""
    scope = _scope(context)
    keys = ("patient_volume", "net_revenue", "total_expense", "contribution_margin", "ebitda_proxy")
    if not scope or not groups or not all(_valid(row, keys + _FIELDS[0]) for row in groups.values()):
        raise ValueError("Complete filters, service-line metrics and variance components are required.")
    status = "REVIEWED" if reviewed is True else "DRAFT · Analyst review required"
    lines = ["# CareOps Insight | Leadership brief", "", f"**{status}** · Synthetic operations", "", scope,
             "", "## Performance", "", "| Service line | Cases | Net revenue | Expense | Margin | EBITDA proxy | Expense variance |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for name, row in sorted(groups.items()):
        amounts = " | ".join(_money(row[k]) for k in keys[1:] + ("expense_variance",))
        lines.append(f"| {name} | {row['patient_volume']:,.0f} | {amounts} |")
    drivers = answer(QUESTIONS[0], context, groups)
    lines.extend(["", "## Expense drivers", "", drivers["text"].removeprefix("Draft · "), "", _NOTES[0],
                  "", "## Baseline forecast", ""])
    if projection and all(row.get("period") and _valid(row, keys) for row in projection):
        lines.extend(["Estimates assume historical patterns continue without scenario adjustments.", "",
                      "| Month | Cases | Net revenue | Expense | Margin | EBITDA proxy |", "|---|---:|---:|---:|---:|---:|"])
        for row in projection:
            amounts = " | ".join(_money(row[k]) for k in keys[1:])
            lines.append(f"| {row['period']} | {row['patient_volume']:,.0f} | {amounts} |")
    else:
        lines.append("Unavailable. A complete baseline forecast is required.")
    lines.extend(["", "## Risks and caveats", "",
                  "Filtered monthly operations and supply totals are simulated. Margin and EBITDA proxy both equal net revenue plus recoveries less operating expense. Actual EBITDA requires accounting adjustments. A seeded mapping defect warrants review.",
                  "", "## Analyst actions", "",
                  "Check the mapping exception, compare unit prices with utilization, and review holdout errors before discussing resource assumptions."])
    return "\n".join(lines) + "\n"
