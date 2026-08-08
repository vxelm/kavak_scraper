from pydantic import BaseModel, ConfigDict, Field
from decimal import Decimal
from datetime import date, datetime

class AutoCard(BaseModel):
    #Identidad
    id: str = Field(..., min_length=1, description="ID Unico del auto")
    url: str = Field(..., min_length=1)

    #Taxonomia derivada de la URL
    brand: str | None
    model: str | None
    version: str | None
    type: str | None
    year_from_url: int | None

    #Atributos del auto
    year: int = Field(..., ge=2000, le=datetime.now().year + 1, description="Anio logico del vehiculo")
    km: int = Field(..., ge=0, description="Kilometraje no puede ser negativo")
    gear: str | None
    details: str | None
    city: str | None

    #Estado comercial
    price: int | None = Field(..., gt=0, description="El precio debe ser mayor a 0 o ser Null")
    discount_offer: bool
    is_reserved: bool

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


class VehicleSpecs(BaseModel):
    model_config = ConfigDict(extra='allow')

    #Motor
    engine_liters: float | None = Field(..., ge=0)
    engine_cm3: int | None = Field(..., ge=0)
    cylinders: int | None = Field(..., ge=0)
    horsepower: int | None = Field(..., ge=0)
    engine_layout: str | None
    engine_type: str | None
    octane: int | None = Field(..., ge=0)

    #Transmision. 'Transmision' viene DOS veces en features con valores distintos:
    #el tipo de caja va a DetailCard.gear y el detalle se queda aqui.
    transmission_detail: str | None
    gears: int | None = Field(..., ge=0)

    #Carroceria y dimensiones
    doors: int | None = Field(..., ge=0)
    length_mm: int | None = Field(..., ge=0)
    width_mm: int | None = Field(..., ge=0)
    height_mm: int | None = Field(..., ge=0)
    gross_weight_kg: int | None = Field(..., ge=0)
    cargo_capacity: int | None = Field(..., ge=0)

    #Seguridad
    airbags: int | None = Field(..., ge=0)
    brake_discs: int | None = Field(..., ge=0)
    brake_discs_vented: int | None = Field(..., ge=0)
    rear_seatbelt_type: str | None

    #Llantas y rines
    rim_diameter_in: int | None = Field(..., ge=0)
    rim_type: str | None
    tire_width: int | None = Field(..., ge=0)
    tire_profile: int | None = Field(..., ge=0)
    tire_speed_rating: str | None
    spare_wheel_type: str | None

    #Consumo declarado en l/100km
    consumption_urban: float | None = Field(..., ge=0)
    consumption_highway: float | None = Field(..., ge=0)
    consumption_combined: float | None = Field(..., ge=0)
    range_combined_km: int | None = Field(..., ge=0)

    #Equipamiento
    headlight_low: str | None
    headlight_high: str | None
    headlight_lens: str | None
    seat_material: str | None
    steering_wheel_material: str | None
    radio: str | None


class DetailCard(BaseModel):
    """Contrato del feed /api/feeds/mx/catalog/{id}.

    Capa bronce: una linea por auto por captura. Todos los campos son obligatorios
    aunque sean nulables; el parser debe devolverlos siempre.
    """

    #Identidad
    id: str = Field(..., min_length=1, description="stockId del feed")
    vin: str | None = Field(..., description="Identificador fisico del vehiculo, sobrevive a un cambio de id")
    unique_identity: str | None = Field(..., description="Segundo id de Kavak, viene dentro de features")
    url: str = Field(..., min_length=1, description="Slug + ?id=, sin los parametros utm que agrega el feed")
    captured_at: date

    #Taxonomia
    brand: str | None
    model: str | None
    version: str | None
    type: str | None
    color: str | None
    traction: str | None
    fuel_type: str | None
    gear: str | None
    passengers: int | None = Field(..., gt=0)

    #Atributos del auto
    year: int = Field(..., ge=2000, le=datetime.now().year + 1, description="Anio logico del vehiculo")
    km: int = Field(..., ge=0, description="Kilometraje no puede ser negativo")
    status: str | None = Field(..., description="Disponible / Apartado / ... unico lugar donde Kavak declara el estado")
    region: str | None
    location: str | None

    #Estado comercial
    price_cash: int | None = Field(..., gt=0)
    price_cash_final: int | None = Field(..., gt=0)
    price_financed: int | None = Field(..., gt=0)
    price_financed_final: int | None = Field(..., gt=0)
    #El feed manda la promocion como FRACCION (0.035212 = 3.52%), con 6 decimales.
    promo_pct_cash: Decimal | None = Field(..., max_digits=8, decimal_places=6, ge=0, le=1)
    promo_pct_financed: Decimal | None = Field(..., max_digits=8, decimal_places=6, ge=0, le=1)
    monthly_payment: Decimal | None = Field(..., max_digits=14, decimal_places=2, ge=0)
    financing_only: bool

    #Señales de condicion y oferta
    opportunities: list[str] = Field(..., description="Solo los slugs; el copy de marketing cambia sin avisar")
    discount_offer: bool = Field(..., description="Derivado de opportunities, equivalente al banner del listado")
    dents_internal: int = Field(..., ge=0)
    dents_external: int = Field(..., ge=0)
    media_count: int = Field(..., ge=0, description="No se descargan las fotos, solo cuantas hay")

    #Ficha tecnica
    specs: VehicleSpecs

