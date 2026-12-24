import pytest
from decimal import Decimal
from src.enricher import get_minimum_upfront_amount, round_money, plan_info_extractor

def test_get_minimum_upfront_amount():
    price = 100
    assert get_minimum_upfront_amount(price) == 16

@pytest.mark.parametrize("tested_v, expected",[
    (1089.1336924494299, Decimal("1089.13")),
    (0.125, Decimal("0.13")),
    (None, None)
])
def test_round_money(tested_v, expected):
    assert round_money(value=tested_v) == expected

def test_plan_info_extractor(api_plan):
    paymentPlans = api_plan['offers']['paymentPlan']['paymentOptions']['UPFRONT_VALUE']
    plan = paymentPlans[0]
    expected = {'term_months': 72, 'monthly_payment': 6784, 'interest_rate': Decimal("20.99"), 'insurance': Decimal("1089.13")}
    assert plan_info_extractor(plan=plan, auto_id="000000") == expected

def test_plan_info_extractor_vacio():
    paymentPlans = {}
    expected = ({'term_months': None, 'monthly_payment': None, 'interest_rate': None, 'insurance': None})
    assert plan_info_extractor(plan=paymentPlans, auto_id="000000") == expected