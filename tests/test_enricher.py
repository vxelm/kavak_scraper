import pytest
from src.enricher import get_minimum_upfront_amount

def test_get_minimum_upfront_amount():
    price = 100
    assert get_minimum_upfront_amount(price) == 16