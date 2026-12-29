from datetime import date

from src.models import Auto, AutoSnapshot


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


def create_snapshot(auto_id="911911", price=2500000, upfront_min=20000, captured_at=date(2026, 12, 28)):
    return AutoSnapshot(
        captured_at=captured_at,
        auto_id=auto_id,
        price=price,
        upfront_min=upfront_min,
        discount_offer=False,
        is_reserved=False,
    )
