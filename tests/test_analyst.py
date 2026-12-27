import pytest
from analyst import answer, brief, QUESTIONS

SCOPE = dict(period="2026 Q4", location="North", service_line="All", cost_center="All")
ROW = dict(total_expense=80, budget_expense=70, expense_variance=10,
           supply_variance=11, nonsupply_variance=-1, patient_volume=10,
           net_revenue=100, recovery_amount=1, budget_revenue=113,
           revenue_variance=-13, contribution_margin=21, ebitda_proxy=21,
           supply_expense_per_case=2, supply_expense=20, hidden="secret")
GROUPS = {"A": ROW, "B": dict(ROW, expense_variance=0, budget_expense=80, supply_variance=1)}


@pytest.mark.parametrize("question", QUESTIONS)
def test_projected_evidence(question):
    response = answer(question, SCOPE, GROUPS)
    assert response["evidence"][0]["service_line"] == "A"
    assert "secret" not in str(response)
    assert all(v in response["notes"] for v in SCOPE.values())


def test_closed_queries():
    assert not answer("most cases for 2033", SCOPE, GROUPS)["evidence"]
    assert not answer(QUESTIONS[0], SCOPE, {})["evidence"]
    assert not answer(QUESTIONS[0], {}, GROUPS)["evidence"]
    assert not answer(QUESTIONS[3], SCOPE, {"A": dict(ROW, supply_expense_per_case=None)})["evidence"]
    assert "No service line" in answer(QUESTIONS[0], SCOPE, {"B": GROUPS["B"]})["text"]


def test_brief():
    assert "DRAFT" in brief(SCOPE, GROUPS, [])
    assert "DRAFT" in brief(SCOPE, GROUPS, [], "true")
    report = brief(SCOPE, GROUPS, [dict(ROW, period="2027-01")], True)
    assert "REVIEWED" in report and "2027-01" in report and "secret" not in report
    with pytest.raises(ValueError):
        brief(SCOPE, {}, [])
