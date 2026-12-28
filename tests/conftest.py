from src.parser import get_cards, read_html
from src.settings import build_url_db
from sqlmodel import Session, SQLModel, create_engine
from pathlib import Path

import src.models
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

@pytest.fixture
def db_session():
    url = build_url_db().set(database="kavak_test")
    assert url.database == "kavak_test"

    engine = create_engine(url=url)
    SQLModel.metadata.create_all(engine)

    with Session(engine) as session:
        yield session

    SQLModel.metadata.drop_all(engine)
    engine.dispose()


