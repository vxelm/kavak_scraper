from sqlmodel import Field, SQLModel
from sqlalchemy import ForeignKeyConstraint
from datetime import date
from decimal import Decimal

class FinancialPlan(SQLModel, table=True):
    __table_args__ = (
        ForeignKeyConstraint(
            ["fecha_captura", "id_auto"],
            ["autosnapshot.fecha_captura", "autosnapshot.id_auto"],
        ),
    )
    
    fecha_captura: date = Field(default_factory=date.today, primary_key=True)
    id_auto: str = Field(primary_key=True)
    plazo: int = Field(primary_key=True)

    mensualidad: int | None
    tasa_interes: Decimal | None = Field(max_digits=14, decimal_places=2) 
    seguro: Decimal | None = Field(max_digits=14, decimal_places=2)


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
    fecha_captura: date = Field(default_factory=date.today, primary_key=True) # Se evalua una vez por cada instancia.
    id_auto: str = Field(primary_key=True, foreign_key="auto.id", index=True)

    #Datos del negocio
    precio: int | None
    tasa_servicio: Decimal | None = Field(max_digits=14, decimal_places=2)
    enganche_simulado: Decimal | None = Field(max_digits=14, decimal_places=2)
    enganche_min: Decimal | None = Field(max_digits=14, decimal_places=2)
    enganche_max: Decimal | None = Field(max_digits=14, decimal_places=2)
    discount_offer: bool
    is_reserved: bool


