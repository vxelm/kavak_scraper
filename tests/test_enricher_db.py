from datetime import date

from src.enricher import get_previous_snapshot, save_batch_to_db
from tests.helpers import create_auto, create_snapshot


def test_previous_snapshot_es_la_mas_reciente(db_session):
    days = [date(2026, 12, 22), date(2026, 12, 28), date(2026, 12, 29)]
    batch = [create_auto()] + [create_snapshot(captured_at=day) for day in days]
    save_batch_to_db(batch_data=batch, db_session=db_session)
    previous_snapshot = get_previous_snapshot(db_session=db_session, auto_id="911911", before=date(2026, 12, 29))
    assert previous_snapshot.captured_at == date(2026, 12, 28)

def test_previous_snapshot_new_car(db_session):
    assert get_previous_snapshot(db_session, auto_id="911911", before=date(2026, 12, 29)) is None