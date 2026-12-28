import pytest

from sqlmodel import select
from datetime import date
from src.models import Auto, AutoSnapshot
from src.enricher import save_batch_to_db, reconcile_auto_state


def test_empty_session(db_session):
    assert db_session.exec(select(Auto)).all() == []

def test_save_auto(db_session):
    auto = create_auto()
    batch = [auto]
    save_batch_to_db(batch_data=batch, db_session=db_session)
    assert db_session.exec(select(Auto)).all() == batch

def create_auto(id="911911", km=150000):
    return Auto(
            id=id,
            url="https://www.kavak.com/mx/usado/porsche-911-30_carrera_pdk-coupe-2022",
            city="Ciudad de México",
            year=2022,
            km=km,
            gear="Automático",
            details="3.0 CARRERA PDK",
            brand="porsche",
            model="911",
            version="30_carrera_pdk",
            type="coupe",
            branch=None)

def test_load_car_twice_no_duplicate(db_session):
    kms = [200000, 300000]
    for km in kms:
        auto = reconcile_auto_state(db_session=db_session, car_temporal=create_auto(km=km))
        save_batch_to_db(batch_data=[auto], db_session=db_session)
    autos = db_session.exec(select(Auto)).all()
    assert len(autos) == 1
    assert autos[0].km == kms[-1]

def create_snapshot(auto_id="911911"):
    return AutoSnapshot(
        captured_at=date(2026, 12, 28),
        auto_id=auto_id,
        price=2500000,
        discount_offer=False,
        is_reserved=False,
    )

def test_load_snapshot_twice_no_duplicate(db_session):
    save_batch_to_db(batch_data=[create_auto()], db_session=db_session)
    save_batch_to_db(batch_data=[create_snapshot()], db_session=db_session)
    db_session.expunge_all()
    save_batch_to_db(batch_data=[create_snapshot()], db_session=db_session)
    assert len(db_session.exec(select(AutoSnapshot)).all()) == 1

def test_batch_with_one_duplicate_keeps_the_rest(db_session):
    ids = [str(600000+i) for i in range(60)]
    batch_autos = [create_auto(id=i) for i in ids]
    save_batch_to_db(batch_data=batch_autos, db_session=db_session)
    duplicated_snapshot = create_snapshot(auto_id=ids[0])
    save_batch_to_db(batch_data=[duplicated_snapshot], db_session=db_session)
    db_session.expunge_all()

    batch_snapshot = [create_snapshot(auto_id=i) for i in ids]
    save_batch_to_db(batch_data=batch_snapshot, db_session=db_session)
    snapshot = db_session.exec(select(AutoSnapshot)).all()
    assert len(snapshot) == 60