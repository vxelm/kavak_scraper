import pytest
from pathlib import Path
from src.backfill_discount_offer import get_html_list, get_discounted_ids

def test_get_html_list(tmp_path):
    (tmp_path / "pagina_1.html").touch()
    (tmp_path / "pagina_2.html").touch()
    htmls = get_html_list(tmp_path)
    assert len(htmls) == 2

def test_get_html_list_no_route(tmp_path):
    with pytest.raises(FileNotFoundError):
        get_html_list(html_dir=tmp_path)

def test_get_discounted_ids_empty_list():
    assert get_discounted_ids(html_list=[]) == set()

def test_get_discounted_ids():
    ids = {'522453', '565702', '504460', '529875', '539348', '565507'}
    pages = [Path(__file__).parent / "fixtures" / "catalogo_pagina.html"]
    assert get_discounted_ids(pages) == ids