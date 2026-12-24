from src.parser import get_cards, read_html
from pathlib import Path

import json
import pytest

@pytest.fixture
def cards():
    route = Path(__file__).parent / "fixtures" / "catalogo_pagina.html"
    return get_cards(read_html(route))

@pytest.fixture
def api_plan():
    json_file = Path(__file__).parent / "fixtures" / "api_plan.json"
    with open(json_file, 'r') as f:
        data = json.load(f)
    return data 