from pathlib import Path
from datetime import date
from src.models import AutoSnapshot
from sqlmodel import Session, select, col
from src.parser import read_html, get_cards, extract_discount_offer


def get_html_list(html_dir: Path) -> list[Path]:
    htmls = sorted(html_dir.glob("*.html"))
    if not htmls:
        raise FileNotFoundError(f"No hay htmls en {html_dir}")
    return htmls

def get_discounted_ids(html_list: list) -> set:
    ids = set()
    for h in html_list:
        soup = read_html(h)
        cards = get_cards(soup)
        for card in cards:
            car_id = card['data-testid'].replace('-', ' ').split()[-1]
            if extract_discount_offer(card=card):
                ids.add(car_id)
    return ids

def find_rows_to_fix(db_session: Session, captured_at: date, ids: set[str]) -> list[AutoSnapshot]:
    stmt = select(AutoSnapshot).where(
        AutoSnapshot.captured_at==captured_at, 
        col(AutoSnapshot.auto_id).in_(ids), 
        col(AutoSnapshot.discount_offer).is_(False)
    )
    return db_session.exec(statement=stmt).all()