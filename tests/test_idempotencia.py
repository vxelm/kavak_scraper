import pytest

from sqlmodel import select, col
from src.models import Auto
from src.enricher import save_batch_to_db


def test_empty_session(db_session):
    assert db_session.exec(select(Auto)).all() == []

def test_save_auto(db_session):
    auto = Auto(
        id="911911",
        url="https://www.kavak.com/mx/usado/porsche-911-30_carrera_pdk-coupe-2022",
        city="Ciudad de México",
        year=2022,
        km=15000,
        gear="Automático",
        details="3.0 CARRERA PDK",
        brand="porsche",
        model="911",
        version="30_carrera_pdk",
        type="coupe",
        branch=None,
    )
    batch = [auto]
    save_batch_to_db(batch_data=batch, db_session=db_session)
    assert db_session.exec(select(Auto)).all() == batch