from pydantic import BaseModel, Field
from datetime import datetime

class Autokavak(BaseModel):
    #NO nulos NO Nones
    id: str = Field(..., min_length=1, description="ID Unico del auto")
    url: str = Field(..., min_length=1)

    #Datos necesarios para el negocio
    price: int | None = Field(..., gt=0, description="El precio debe ser mayor a 0 o ser Null")
    year: int = Field(..., ge=2000, le=datetime.now().year + 1, description="Anio logico del vehiculo")
    km: int = Field(..., ge=0, description="Kilometraje no puede ser negativo")

    discount_offer: bool = Field(default=False)
    is_reserved: bool = Field(default=False)
    
    #Datos que pueden ser nulos o vacios
    city: str | None = None
    gear: str | None = None
    details: str | None = None