from pathlib import Path
from datetime import date
from src.models import AutoSnapshot
from sqlmodel import Session, select, col
from src.database import get_engine
from src.parser import read_html, get_cards, extract_discount_offer

import argparse
import sys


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
    """Devuelve los snapshots de los ids que tienen discount_offer en True,
    capturados en la misma fecha y con la col discount_offer en False"""
    stmt = select(AutoSnapshot).where(
        AutoSnapshot.captured_at==captured_at, 
        col(AutoSnapshot.auto_id).in_(ids), 
        col(AutoSnapshot.discount_offer).is_(False)
    )
    return db_session.exec(statement=stmt).all()

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Corrige discount_offer desde el HTML guardado.")
    parser.add_argument("--date", type=date.fromisoformat, required=True)
    parser.add_argument("--html-dir", type=Path, required=True)
    parser.add_argument("--apply", action="store_true", required=False)
    parser.add_argument("--expected", type=int, required=False)
    return parser.parse_args()

def fix_rows(db_session: Session, rows: list[AutoSnapshot]) -> int:
    """Marca las capturas con descuento y devuelve cuantas cambio"""
    for row in rows:
        row.discount_offer = True
    db_session.commit()
    return len(rows)

def main():
    args = parse_args()
    capture_at = args.date
    html_dir = args.html_dir
    to_apply = args.apply
    expected = args.expected

    html_list = get_html_list(html_dir=html_dir)
    ids = get_discounted_ids(html_list=html_list)
    with Session(get_engine()) as session:
        rows_to_fix = find_rows_to_fix(db_session=session, captured_at=capture_at, ids=ids)
        if to_apply:
            if (expected != len(rows_to_fix)):
                sys.exit(f"ABORTADO: Se encontraron {len(rows_to_fix)} filas y se esperaban {expected}.")
            rows_fixed = fix_rows(session, rows_to_fix)
            print(f"{capture_at}: {rows_fixed} filas corregidas.")
        else: 
            print(f"DRY RUN {capture_at}: {len(rows_to_fix)} filas por corregir")


if __name__ == '__main__':
    main()