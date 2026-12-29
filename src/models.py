from sqlmodel import Field, SQLModel
from sqlalchemy import ForeignKeyConstraint
from datetime import date
from decimal import Decimal

class FinancialPlan(SQLModel, table=True):
    __table_args__ = (
        ForeignKeyConstraint(
            ["captured_at", "auto_id"],
            ["autosnapshot.captured_at", "autosnapshot.auto_id"],
        ),
    )
    
    captured_at: date = Field(default_factory=date.today, primary_key=True)
    auto_id: str = Field(primary_key=True)
    term_months: int = Field(primary_key=True)

    monthly_payment: int | None
    interest_rate: Decimal | None = Field(max_digits=14, decimal_places=2) 
    insurance: Decimal | None = Field(max_digits=14, decimal_places=2)


class Auto(SQLModel, table=True):
    #NO nulos NO Nones
    id: str = Field(primary_key=True)
    url: str
    city: str | None

    #Datos necesarios para el negocio
    year: int 
    km: int 

    #Datos que pueden ser nulos o vacios
    gear: str | None
    details: str | None

    #Detalles del auto
    brand: str | None
    model: str | None
    version: str | None
    type: str | None
    branch:  str | None


class AutoSnapshot(SQLModel, table=True):
    #Llave foranea apuntando a tabla 'auto'
    captured_at: date = Field(default_factory=date.today, primary_key=True) # Se evalua una vez por cada instancia.
    auto_id: str = Field(primary_key=True, foreign_key="auto.id", index=True)

    #Datos del negocio
    price: int | None
    service_fee: Decimal | None = Field(max_digits=14, decimal_places=2)
    upfront_sim: Decimal | None = Field(max_digits=14, decimal_places=2)
    upfront_min: Decimal | None = Field(max_digits=14, decimal_places=2)
    upfront_max: Decimal | None = Field(max_digits=14, decimal_places=2)
    discount_offer: bool
    is_reserved: bool

    plans_observed_at: date | None = None # Cuando la API respondio, si es menor a capture_at es una copia.


