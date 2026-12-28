from pathlib import Path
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