from src.parser import extract_price, extract_city, extract_subtitle
from src.parser import extract_banner, RESERVED_PATTERN, build_auto_data
from pathlib import Path
import pytest
from bs4 import BeautifulSoup

def test_get_card(cards):
    assert len(cards) == 30

@pytest.mark.parametrize("position, expected_price", [
    (0, 255999),
    (1, 425999),
    (2, 267999),
    (15, 335999)
])
def test_extract_price(cards, position, expected_price):
    assert extract_price(cards[position], car_id="000000") == expected_price

def test_extract_price_no_price():
    card = BeautifulSoup("<a></a>", "html.parser")
    assert extract_price(card, car_id="000000") is None

@pytest.mark.parametrize("position, expected_city",[
    (0, "Ciudad de México"),
    (1, "Ciudad de México"),
    (2, "Ciudad de México"),
])
def test_extract_city(cards, position, expected_city):
    assert extract_city(cards[position], car_id="000000") == expected_city

def test_extract_city_other():
    card = BeautifulSoup(
        '<a><p class="product_cardProduct__footerInfo">Monterrey • Entrega hoy</p></a>',
        "html.parser",
    )
    assert extract_city(card, car_id="000000") == "Monterrey"

@pytest.mark.parametrize("position, expected",[
    (0, {"year": 2020, "km": 63000, "details": "2.0 LX AUTO", "shift": "Automático"}),
    (20, {"year": 2019, "km": 123687, "details": "1.2 LT B", "shift": "Manual"}),
])
def test_extract_subtitle(cards, position, expected):
    assert extract_subtitle(cards[position], car_id="000000") == expected

def test_extract_subtitle_tag_not_exist():
    card = BeautifulSoup("<a></a>", "html.parser")
    expected = {"year": None, "km": None, "details": None, "shift": None}
    assert extract_subtitle(card, car_id="000000") == expected

def test_extract_banner_reserved():
    card = BeautifulSoup("<a><span>Apartado</span></a>", "html.parser")    
    assert extract_banner(card, RESERVED_PATTERN) is True

def test_extract_banner_not_reserved(cards):
    card = cards[0]
    assert extract_banner(card, RESERVED_PATTERN) is False

@pytest.mark.parametrize("position, expected", [
    (0, False),
    (15, True)
])
def test_discount_offer(cards, position, expected):
    data = build_auto_data(car_id="000000", c=cards[position])
    assert data["discount_offer"] is expected

@pytest.mark.parametrize("position, id_test, expected",[
    (0, "572198", {
            "id": "572198",
            "url": "https://www.kavak.com/mx/usado/kia-sportage-20_lx_auto-suv-2020",
            "brand": "kia",
            "model": "sportage",
            "version": "20_lx_auto",
            "type": "suv",
            "year_from_url": "2020",
            "year": 2020,
            "km": 63000,
            "gear": "Automático",
            "details": "2.0 LX AUTO",
            "city": "Ciudad de México",
            "price": 255999,
            "discount_offer": False,
            "is_reserved": False}),
])
def test_build_auto_data(cards, position, id_test, expected):
    assert build_auto_data(car_id=id_test, c=cards[position]) == expected