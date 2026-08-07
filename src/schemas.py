from pydantic import BaseModel, Field
from decimal import Decimal
from datetime import datetime

class AutoBase(BaseModel):
    #NO nulos NO Nones
    id: str = Field(..., min_length=1, description="ID Unico del auto")
    url: str = Field(..., min_length=1)

    year: int = Field(..., ge=2000, le=datetime.now().year + 1, description="Anio logico del vehiculo")
    km: int = Field(..., ge=0, description="Kilometraje no puede ser negativo")

    #Datos que pueden ser nulos
    city: str | None
    gear: str | None
    details: str | None


class AutoCard(AutoBase):
    #Datos necesarios para el negocio
    price: int | None = Field(..., gt=0, description="El precio debe ser mayor a 0 o ser Null")
    discount_offer: bool
    is_reserved: bool
    

class AutoIn(AutoBase):
    #Detalles del auto
    brand: str | None
    model: str | None
    version: str | None
    type: str | None
    branch:  str | None


class AutoSnapshotIn(BaseModel):
    #Llave foranea apuntando a tabla 'auto'
    auto_id: str = Field(..., min_length=1, description="ID Unico del auto")

    #Datos del negocio
    price: int | None = Field(..., gt=0)
    service_fee: Decimal | None = Field(..., max_digits=14, decimal_places=2, ge=0)
    upfront_sim: Decimal | None = Field(..., max_digits=14, decimal_places=2, ge=0)
    upfront_min: Decimal | None = Field(..., max_digits=14, decimal_places=2, ge=0)
    upfront_max: Decimal | None = Field(..., max_digits=14, decimal_places=2, ge=0)
    discount_offer: bool
    is_reserved: bool


class FinancialPlanIn(BaseModel):
    auto_id: str = Field(..., min_length=1, description="ID Unico del auto")
    term_months: int = Field(..., gt=0, le=72, description="Plazo en numero de meses")
    monthly_payment: int | None = Field(..., gt=0)
    interest_rate: Decimal | None = Field(..., max_digits=14, decimal_places=2, ge=0)
    insurance: Decimal | None = Field(..., max_digits=14, decimal_places=2, ge=0)
