from src.parser import get_cards, read_html
from pathlib import Path
import pytest

@pytest.fixture
def cards():
    route = Path(__file__).parent / "fixtures" / "catalogo_pagina.html"
    return get_cards(read_html(route))