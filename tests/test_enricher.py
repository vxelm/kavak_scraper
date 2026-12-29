import pytest
import requests
from decimal import Decimal
from src.enricher import get_minimum_upfront_amount, round_money, plan_info_extractor, upfront_info_extractor, extract_financial_info, build_snapshot_data, api_requester, needs_api
from tests.helpers import create_snapshot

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

def test_upfront_info_extractor(api_plan):
    inputData = api_plan['offers']['inputData']
    expeted = (35039, 34493, 172461.75)  
    assert upfront_info_extractor(inputData=inputData, auto_id="000000") == expeted

def test_upfront_info_extractor_vacio():
    assert upfront_info_extractor(inputData={}, auto_id="000000") == None


def test_extract_financial_info(api_plan):
    paymentPlans = api_plan['offers']['paymentPlan']['paymentOptions']['UPFRONT_VALUE']
    assert len(extract_financial_info(auto_id="000000", paymentPlans=paymentPlans)) == 6

def test_extract_financial_info_vacio():
    paymentPlans = {}
    assert len(extract_financial_info(auto_id="000000", paymentPlans=paymentPlans)) == 0

def test_extract_financial_info_roto():
    assert extract_financial_info(auto_id="000000", paymentPlans=[{}]) == []

def test_build_snapshot_data(api_plan):
    inputData = api_plan['offers']['inputData']
    car = {"id": "512395", "price": 218999, "discount_offer": False, "is_reserved": False}
    expected = {
        'auto_id': "512395",
        'price': 218999,
        'service_fee': Decimal("10949.95"),
        'upfront_sim': Decimal("35039.00"),
        'upfront_min': Decimal("34493.00"),
        'upfront_max': Decimal("172461.75"),
        'discount_offer': False,
        'is_reserved': False,
    }
    assert build_snapshot_data(car=car, inputData=inputData) == expected

def test_build_snapshot_data_sin_api():
    inputData = None
    car = {"id": "512395", "price": 218999, "discount_offer": False, "is_reserved": False}
    expected = {
            'auto_id': "512395",
            'price': 218999,
            'service_fee': Decimal("10949.95"),
            'upfront_sim': None,
            'upfront_min': None,
            'upfront_max': None,
            'discount_offer': False,
            'is_reserved': False,
        }
    assert build_snapshot_data(car=car, inputData=inputData) == expected

def test_api_requester_fail(monkeypatch: pytest.MonkeyPatch):
    def get_false(*args, **kwargs):
        raise requests.exceptions.ConnectionError("No Connection")

    session = requests.Session()
    monkeypatch.setattr(session, "get", get_false)

    result = api_requester(auto_id="000000", slug="https://auto.com", price=100000, session=session)
    assert result is None


def test_api_requester_timeout(monkeypatch: pytest.MonkeyPatch):
    def get_timeout(*args, **kwargs):
        raise requests.exceptions.Timeout

    session = requests.Session()
    monkeypatch.setattr(session, "get", get_timeout)

    result = api_requester(auto_id="000000", slug="https://auto.com", price=100000, session=session)
    assert result is None

def test_api_requester_429(monkeypatch: pytest.MonkeyPatch):
    def get_429(*args, **kwargs):
        response = requests.Response()
        response.status_code = 429
        return response

    session = requests.Session()
    monkeypatch.setattr(session, "get", get_429)

    result = api_requester(auto_id="000000", slug="https://auto.com", price=100000, session=session)
    assert result is None

def test_extract_financial_info_plan_no_available():
    plan = {"enabled": False, "installments": 12, "installmentsPeriod": "12 Meses"}
    assert extract_financial_info(auto_id="000000", paymentPlans=[plan]) == []

@pytest.mark.parametrize("price, previous ,expeted", [
    (None,   create_snapshot(price=100000), False),
    (200000, None, True),
    (200000, create_snapshot(price=300000), True),
    (100000, create_snapshot(price=None, upfront_min=None), True),
    (100000, create_snapshot(price=100000, upfront_min=None), True),
    (100000, create_snapshot(price=100000), False),])
def test_needs_api(price, previous, expeted):
    assert needs_api(price=price, previous=previous) == expeted