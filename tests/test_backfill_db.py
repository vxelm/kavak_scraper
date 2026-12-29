from datetime import date

from src.backfill_discount_offer import find_rows_to_fix, fix_rows
from src.enricher import save_batch_to_db
from src.models import AutoSnapshot
from tests.helpers import create_auto, create_snapshot

DIA = date(2026, 12, 22)
OTRO_DIA = date(2026, 12, 23)


def crear_datos(db_session):
    autos = [create_auto(id=i) for i in ("1", "2")]
    capturas = [create_snapshot(auto_id=i, captured_at=dia) for dia in (DIA, OTRO_DIA) for i in ("1", "2")]
    save_batch_to_db(autos + capturas, db_session)

def test_backfill_fix(db_session):
    crear_datos(db_session)
    rows = find_rows_to_fix(db_session, DIA, {"1"})
    assert fix_rows(db_session, rows) == 1

    db_session.expunge_all()
    assert db_session.get(AutoSnapshot, (DIA, "1")).discount_offer is True
    assert db_session.get(AutoSnapshot, (DIA, "2")).discount_offer is False
    assert db_session.get(AutoSnapshot, (OTRO_DIA, "1")).discount_offer is False
                          
def test_backfill_dos_veces_no_change_anything(db_session):
    crear_datos(db_session)
    rows = find_rows_to_fix(db_session, DIA, {"1"})
    fix_rows(db_session, rows)
    assert find_rows_to_fix(db_session, DIA, {"1"}) == []