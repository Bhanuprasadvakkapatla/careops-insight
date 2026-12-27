"""Pure operations analytics. See docs/analytics.md for assumptions."""
from collections import defaultdict
from math import fsum, isfinite

COMPONENTS = ('patient_volume', 'net_revenue', 'recovery_amount', 'supply_expense',
              'labor_expense', 'other_operating_expense')
FIELDS = COMPONENTS + ('budget_revenue', 'budget_expense', 'budget_supply_expense')
OUTCOMES = ('patient_volume', 'net_revenue', 'total_expense',
            'contribution_margin', 'ebitda_proxy')


def ratio(value, denominator):
    if denominator is None or not isfinite(denominator) or denominator <= 0:
        return None
    return value / denominator if value is not None and isfinite(value) else None


def _profit(d):
    expense = d['labor_expense'] + d['other_operating_expense'] + d['supply_expense']
    margin = d['net_revenue'] + d['recovery_amount'] - expense
    d.update(total_expense=expense, contribution_margin=margin, ebitda_proxy=margin)


def metrics(rows):
    """Aggregate validated operations joined to one supply total per operations row."""
    rows = list(rows)
    if not rows:
        return {}
    d = {}
    for key in FIELDS:
        values = [row[key] for row in rows]
        if key == 'patient_volume' or key.startswith('budget_'):
            if any(v is None or not isfinite(v) for v in values):
                d[key] = None
                continue
        d[key] = fsum(values)
    _profit(d)
    d['contribution_margin_rate'] = ratio(d['contribution_margin'],
                                          d['net_revenue'] + d['recovery_amount'])
    d['expense_per_case'] = ratio(d['total_expense'], d['patient_volume'])
    d['supply_expense_per_case'] = ratio(d['supply_expense'], d['patient_volume'])
    for item, actual in [('expense', 'total_expense'), ('revenue', 'net_revenue'),
                         ('supply', 'supply_expense')]:
        budget = d['budget_' + ('supply_expense' if item == 'supply' else item)]
        gap = round(d[actual] - budget, 2) if budget is not None else None
        d[item + '_variance'] = gap
        d[item + '_variance_rate'] = ratio(gap, budget)
    d['nonsupply_variance'] = None
    if d['expense_variance'] is not None and d['supply_variance'] is not None:
        d['nonsupply_variance'] = round(d['expense_variance'] - d['supply_variance'], 2)
    return d


def _shift(period, n):
    year, month = map(int, period.split('-'))
    carry, index = divmod(month - 1 + n, 12)
    return f'{year + carry:04d}-{index + 1:02d}'


def flags(rows):
    """Supply rows at category grain. Skip incomplete comparison windows."""
    grouped = defaultdict(lambda: defaultdict(list))
    for row in rows:
        grouped[row['supply_category_id']][row['period']].append(row)
    output = []
    for category, months in grouped.items():
        for period, current in months.items():
            prior = [_shift(period, i) for i in (-3, -2, -1)]
            if not all(p in months for p in prior):
                continue
            previous = [r for p in prior for r in months[p]]
            for source, metric in [('supply_expense', 'supply_expense_per_case'),
                                   ('units_used', 'units_per_case')]:
                def per_case(group):
                    if any(r['cases_supported'] is None for r in group):
                        return None
                    return ratio(fsum(r[source] for r in group),
                                 fsum(r['cases_supported'] for r in group))
                baseline, observed = per_case(previous), per_case(current)
                if baseline is None or baseline <= 0 or observed is None:
                    continue
                threshold = baseline * 1.10
                if observed > threshold:
                    output.append(dict(period=period, supply_category_id=category,
                                       metric=metric, baseline_start=prior[0],
                                       baseline_end=prior[-1], baseline=baseline,
                                       observed=observed, threshold=threshold,
                                       reason='More than 10% above prior three months per case'))
    return sorted(output, key=lambda r: r['period'], reverse=True)


def _predict(history, horizon, adjusted=True, volume=0, supply=0, labor=0, ramp=0):
    scale = {}
    for key in COMPONENTS:
        recent = fsum(r[key] for r in history[-3:])
        prior = fsum(r[key] for r in history[-15:-12])
        scale[key] = recent / prior if adjusted and prior > 0 else 1
    result = []
    for step in range(1, horizon + 1):
        source = history[-13 + step]
        values = {k: source[k] * scale[k] for k in COMPONENTS}
        increment = min(3, max(0, step - ramp + 1)) * .05 if ramp else 0
        demand = 1 + volume / 100 + increment
        for key in ('patient_volume', 'net_revenue', 'recovery_amount', 'supply_expense'):
            values[key] *= demand
        values['supply_expense'] *= 1 + supply / 100
        for key in ('labor_expense', 'other_operating_expense'):
            values[key] *= 1 + labor / 100
        _profit(values)
        result.append(dict(period=_shift(history[-1]['period'], step),
                           **{k: values[k] for k in OUTCOMES}))
    return result


def forecast(rows, volume=0, supply=0, labor=0, ramp=0):
    """Six future months, fixed-origin holdout of the final three observations."""
    if ramp not in range(7) or any(not isfinite(x) or x < -100 for x in (volume, supply, labor)):
        raise ValueError('Use percentages ≥ −100 and ramp month 0–6.')
    monthly = defaultdict(list)
    for r in rows:
        monthly[r['period']].append(r)
    dates = sorted(monthly)
    if len(dates) < 18 or any(_shift(a, 1) != b for a, b in zip(dates, dates[1:])):
        raise ValueError('Select at least 18 consecutive months of history.')
    history = [dict(period=p, **metrics(monthly[p])) for p in dates]
    if any(r['patient_volume'] is None for r in history):
        raise ValueError('Forecast requires complete monthly volume.')
    train, test = history[:-3], history[-3:]
    backtest = []
    for model, adjusted in [('Scaled seasonal', True), ('Seasonal naive', False)]:
        predictions = _predict(train, 3, adjusted)
        for key in OUTCOMES:
            error = fsum(abs(p[key] - t[key]) for p, t in zip(predictions, test))
            backtest.append(dict(metric=key, model=model, mae=error / len(test),
                                 wape=ratio(error, fsum(abs(t[key]) for t in test))))
    return dict(history_start=dates[0], history_end=dates[-1], holdout_start=dates[-3],
                holdout_end=dates[-1], backtest=backtest, baseline=_predict(history, 6),
                scenario=_predict(history, 6, volume=volume, supply=supply, labor=labor, ramp=ramp))
