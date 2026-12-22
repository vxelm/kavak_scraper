import pytest
from src.crawler import generate_filepath, save_to_disk
from pathlib import Path

def test_generate_filepath():
    resultado = generate_filepath(Path("data"), 3)
    assert resultado == Path("data/pagina_3.html")

def test_save_to_disk_existente(tmp_path):
    file = tmp_path / "pagina_1.html"
    contenido = "<html>data</html>"
    save_to_disk(file, contenido)
    assert file.read_text(encoding="utf-8") == "<html>data</html>"

def test_save_to_disk_inexistente(tmp_path):
    file = tmp_path / "inexistente" / "pagina_1.html"
    with pytest.raises(FileNotFoundError):
        save_to_disk(file, "contenido")




