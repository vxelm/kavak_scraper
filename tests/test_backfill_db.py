from datetime import date

from src.backfill_discount_offer import find_rows_to_fix, fix_rows
from src.enricher import save_batch_to_db
from src.models import AutoSnapshot
from tests.helpers import create_auto, create_snapshot

DAY = date(2026, 12, 22)
OTHER_DAY = date(2026, 12, 23)

def create_data(db_session):
    autos = [create_auto(id=i) for i in ("1", "2")]
    previous_snapshots = [create_snapshot(auto_id=i, captured_at=day) for day in (DAY, OTHER_DAY) for i in ("1", "2")]
    save_batch_to_db(autos + previous_snapshots, db_session)

def test_backfill_fix(db_session):
    #1. que debe existir en la base de datos
    create_data(db_session)
    #2. que es lo que estoy probando
    rows = find_rows_to_fix(db_session, captured_at=DAY, ids={"2"})
    #3. que deberia haber cambiado
    assert fix_rows(db_session, rows) == 1

    db_session.expunge_all()

    assert db_session.get(AutoSnapshot, (DAY, "2")).discount_offer is True
    assert db_session.get(AutoSnapshot, (DAY, "1")).discount_offer is False
    assert db_session.get(AutoSnapshot, (OTHER_DAY, "2")).discount_offer is False

def test_backfill_twice_no_change_anything(db_session):
    #1. Que debe existir
    create_data(db_session)
    rows = find_rows_to_fix(db_session, DAY, {"1"})
    fix_rows(db_session, rows)
    assert find_rows_to_fix(db_session, DAY, {"1"}) == []