import pytest
from analytics import metrics, flags, forecast


def history():
    return [dict(period=f'{2025+i//12}-{1+i%12:02d}', patient_volume=10,
                 net_revenue=160, recovery_amount=20, supply_expense=50,
                 labor_expense=40, other_operating_expense=10,
                 budget_revenue=150, budget_expense=80, budget_supply_expense=45)
            for i in range(24)]


def test_budget_and_ratios():
    a, b = history()[:2]
    b['patient_volume'] = 30
    m = metrics([a, b])
    assert m['total_expense'] == 200
    assert m['contribution_margin'] == m['ebitda_proxy'] == 160
    assert m['contribution_margin_rate'] == 160/360
    assert m['expense_per_case'] == 5 and m['supply_expense_per_case'] == 2.5
    assert m['expense_variance'] == 40 and m['expense_variance_rate'] == .25
    assert m['supply_variance'] == 10 and m['nonsupply_variance'] == 30
    assert m['revenue_variance'] == 20
    assert metrics([]) == {}


@pytest.mark.parametrize('missing', [None, 0])
def test_invalid_denominator(missing):
    m = metrics([dict(history()[0], patient_volume=missing, budget_expense=missing,
                      net_revenue=0, recovery_amount=0)])
    assert m['expense_variance_rate'] is m['expense_per_case'] is None
    assert m['contribution_margin_rate'] is m['supply_expense_per_case'] is None


def test_pool_prior_cases():
    rows = [dict(r, cases_supported=n, supply_expense=s, supply_category_id=1,
                 units_used=n) for r, n, s in zip(history(), [1, 2, 7, 10], [5, 25, 70, 110])]
    assert not flags(rows)
    rows[-1]['supply_expense'] += 1
    flag, = flags(rows)
    assert flag['observed'] == 11.1 and flag['baseline'] == 10
    assert flag['threshold'] == 11 and flag['baseline_start'] == '2025-01'
    assert not flags(rows[1:])


def test_holdout_and_refit():
    data = history()
    for r in data[-3:]:
        r['patient_volume'] = 20
    f = forecast(data)
    assert f['holdout_start'] == '2026-10'
    assert f['baseline'] == f['scenario']
    assert f['baseline'][0]['patient_volume'] == 20
    assert f['baseline'][-1]['period'] == '2027-06'
    scores = [r for r in f['backtest'] if r['metric'] == 'patient_volume']
    assert len(scores) == 2 and all(r['mae'] == 10 and r['wape'] == .5 for r in scores)


def test_ramp_and_cost():
    f = forecast(history(), volume=10, supply=20, labor=5, ramp=2)
    assert f['scenario'][0]['total_expense'] == pytest.approx(50*1.1*1.2 + 50*1.05)
    assert [r['patient_volume'] for r in f['scenario']] == pytest.approx([11,11.5,12,12.5,12.5,12.5])
    with pytest.raises(ValueError):
        forecast(history()[:17])
    with pytest.raises(ValueError):
        forecast(history()[:10] + history()[11:])
