from typing import Optional, Tuple, Dict, List, Any
from decimal import Decimal, ROUND_HALF_UP
from sqlalchemy.exc import SQLAlchemyError, IntegrityError, DataError
from datetime import date
from glob import glob

from src.models import Auto, AutoSnapshot, FinancialPlan
from src.schemas import AutoSnapshotIn, FinancialPlanIn, AutoCard
from pydantic import ValidationError

from src.logger import setup_logging
from src.database import get_engine, create_db_n_tables
from sqlmodel import Session, select, col
from src import settings

import requests
import logging
import random
import json
import time
import sys


# Configurando logger
setup_logging()
logger = logging.getLogger(__name__)


# Example: 'https://www.kavak.com/api/vip-ui/mx/calculator/468814?upfront-amount=116499'
FINANCIAL_API = 'https://www.kavak.com/api/vip-ui/mx/calculator'
DEFAULT_HEADERS = {
    'Accept-Language': 'es-MX,es;q=0.9',
    'Accept-Encoding': 'gzip, deflate, br',
    'Connection': 'keep-alive'
}
BATCH_SIZE = 60 # 6 Registros de planes por cada 10 autos


# Configuracion
def get_raw_json_path() -> Optional[str]:
    """Retorna el ultimo archivo json en el directorio de datos crudos"""
    JSON_FILES = glob(f"{settings.LISTING_JSON_DIR}/*.jsonl")
    JSON_FILES.sort()
    
    try:
        json_path = JSON_FILES[-1]
        logger.info("Archivo encontrado: %s", json_path)
    except IndexError:
        logger.error("Archivo json no encontrado.")
        sys.exit()

    return json_path


def get_minimum_upfront_amount(price: int) -> int:
    """Retorna el 16% sobre el valor del vehiculo como enganche"""
    return int(price * 0.16)


def round_money(value: Optional[float]) -> Optional[Decimal]:
    """La API devuelve flotantes de hasta 13 decimales; las columnas son NUMERIC(14, 2)."""
    if value is None:
        return None
    return Decimal(str(value)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def get_fresh_session() -> requests.Session:
    """Crea una sesion nueva, limpiando asi los headers y cookies"""
    s = requests.Session()
    s.headers.update(DEFAULT_HEADERS)
    ua = random.choice(settings.USER_AGENTS)
    s.headers.update({'User-Agent': ua})
    return s

def get_previous_snapshot(db_session: Session, auto_id: str, before: date) -> Optional[AutoSnapshot]:
    stmt = select(AutoSnapshot).where(AutoSnapshot.auto_id == auto_id, col(AutoSnapshot.captured_at) < before).order_by(col(AutoSnapshot.captured_at).desc())
    return db_session.exec(statement=stmt).first()

def copy_previous_plan(db_session: Session, previous: AutoSnapshot) -> tuple[Dict, List[Dict]]:
    input_data = {
        'value': previous.upfront_sim,
        'min': previous.upfront_min,
        'max': previous.upfront_max,
    }

    stmt = select(FinancialPlan).where(
        col(FinancialPlan.auto_id) == previous.auto_id,
        col(FinancialPlan.captured_at) == previous.captured_at,
        col(FinancialPlan.monthly_payment).is_not(None)
    )
    plans = db_session.exec(statement=stmt).all()
    return input_data, [plan.model_dump(exclude={'captured_at'}) for plan in plans]


def needs_api(price: Optional[int], previous: Optional[AutoSnapshot]) -> bool:
    """Decide si hay que pedir los planes o se pueden copiar de la captura anterior"""
    if price is None: return False
    if previous is None: return True
    if previous.price != price: return True
    if previous.upfront_min is None: return True
    return False
    
def api_requester(auto_id: str, slug: str, price: int, session: requests.Session) -> Optional[requests.Response]:
    """Realiza las peticiones a la API Financiera de Kavak para obtener los distintos planes de financiamiento."""
    api_url = f"{FINANCIAL_API}/{auto_id}"
    upfront_amount = get_minimum_upfront_amount(price)
    query_params = {
        'upfront-amount': upfront_amount
    }

    dynamic_headers = {
        'Referer' : f"{slug}?id={auto_id}"
    }

    try:
        response = session.get(api_url, headers=dynamic_headers, params=query_params, timeout=10)
        response.raise_for_status()
        return response

    except requests.exceptions.RequestException as e:
        logger.error(f"Error conectando con auto {auto_id}: {e}")
    
        return None


def plan_info_extractor(plan: Dict, auto_id: str):
    """Extrae mensualidades, enganche, tasa y seguro del plan que se le pase."""

    info = {'term_months': None, 'monthly_payment': None, 'interest_rate': None, 'insurance': None}

    try:
        info['term_months'] = plan['installments']
        info['monthly_payment'] = plan['value']
        info['interest_rate'] = round_money(plan['rate'])

        if plan['insurance']:
            info['insurance'] = round_money(plan['insurance']['installmentAmount'])

    except (KeyError, TypeError) as e:
        logger.error("Sucedio un error extrayendo los planes del auto: %s. Error: %s", auto_id, e)
    return info


def upfront_info_extractor(inputData: Dict[str, Any], auto_id: str) -> Optional[Tuple[int, int, int]]:
    """Extrae el valor del enganche simulado, el enganche minimo y enganche maximo"""
    try:
        value = inputData['value']
        min_upfront_value = inputData['min']
        max_upfront_value = inputData['max']
        return value, min_upfront_value, max_upfront_value
    
    except (KeyError, TypeError) as e:
        logger.error("Sucedio un error extrayendo los enganches del auto: %s. Error: %s", auto_id, e)
        return None


def extract_financial_info(auto_id: str, paymentPlans: Dict[str, Any]) -> List[Dict]:
    """Un diccionario por plan de financiamiento, con las columnas de la tabla financialplan."""
    return [
        {
            'auto_id': auto_id,
            'term_months': plans_info['term_months'],
            'monthly_payment': plans_info['monthly_payment'],
            'interest_rate': plans_info['interest_rate'],
            'insurance': plans_info['insurance'],
        }
        for plan in paymentPlans
        if plan.get("enabled", True) and (plans_info := plan_info_extractor(plan, auto_id)) and plans_info['term_months']]


def build_snapshot_data(car: Dict, inputData: Optional[Dict[str, Any]]) -> Dict:
    """Arma las columnas de autosnapshot: lo que cambia captura a captura."""
    price = car['price']
    upfront_data = upfront_info_extractor(inputData, car['id']) if inputData else None
    value, min_upfront, max_upfront = upfront_data if upfront_data else (None, None, None)

    return {
        'auto_id': car['id'],
        'price': price,
        'service_fee': round_money(float(price) * 0.05) if price else None,
        'upfront_sim': round_money(value),
        'upfront_min': round_money(min_upfront),
        'upfront_max': round_money(max_upfront),
        'discount_offer': car['discount_offer'],
        'is_reserved': car['is_reserved'],
    }


def save_batch_to_db(batch_data: List, db_session: Session) -> None:
    """Maneja los batches para su guardado cuando se supera el BATCH_SIZE definido como limite."""
    if not batch_data:
        return
    try:
        for record in batch_data:
            try:
                with db_session.begin_nested():
                    db_session.add(record)
            except (IntegrityError, DataError) as e:
                logger.warning("Registro descartado: %s", e.orig)
        db_session.commit()
        
    except SQLAlchemyError as e:
        db_session.rollback()
        logger.error("Fallo el guardado del batch (%s registros): %s", len(batch_data), e)


def load_financial_plan(car_id: str, plan: Dict) -> Optional[FinancialPlan]:
    """
    Valida el plan con FinancialPlanIn y devuelve el modelo de tabla.
    Si faltan datos o hay un error de validación, lo registra y devuelve None.
    """
    try:
        validado = FinancialPlanIn(**plan)
        return FinancialPlan(**validado.model_dump())
    except ValidationError as e:
        logger.warning("El auto con id: %s tiene los datos incompletos o corruptos: %s", car_id, e)


def load_snapshot(car_id: str, snapshot: Dict) -> Optional[AutoSnapshot]:
    """Valida la captura con AutoSnapshotIn y devuelve el modelo de tabla."""
    try:
        validado = AutoSnapshotIn(**snapshot)
        return AutoSnapshot(**validado.model_dump())
    except ValidationError as e:
        logger.warning("La captura del auto %s tiene datos incompletos o corruptos: %s", car_id, e)


def load_new_car(car: Dict) -> Optional[AutoCard]:
    """Valida la linea del JSONL con el AutoCard mismo que uso parser para escribirlo, 
    y devuelve un modelo de tabla con las columnas desempaquetadas."""
    try:
        valid_car = AutoCard(**car)
        return Auto(**{k: v for k, v in valid_car.model_dump().items() if k in Auto.model_fields})
    except ValidationError as e:
        logger.warning("El auto con id: %s tiene los datos incompletos o corruptos: %s", car.get('id'), e)


def reconcile_auto_state(db_session: Session, car_temporal: Auto) -> Auto:
    """Los datos que cambian con el tiempo viven en autosnapshot; aqui solo se refrescan
    los atributos estaticos que Kavak puede corregir sobre un auto ya existente."""
    car_db = db_session.get(Auto, car_temporal.id)
    if car_db:
        car_db.url = car_temporal.url
        car_db.km = car_temporal.km
        car_db.city = car_temporal.city
        car_db.details = car_temporal.details

        auto_oficial = car_db
    else: # Si el auto NO existe
        auto_oficial = car_temporal

    return auto_oficial

def main():
    #Aseguramos que la DDBB exista
    create_db_n_tables()

    batch_buffer = []
    raw_json_path = get_raw_json_path()
    current_session = get_fresh_session()
    logger.info("Sesion inical creada.")
    
    with open(raw_json_path, 'r', encoding='utf-8') as f, Session(get_engine()) as db_session:
        for i, line in enumerate(f):
            # if i>=5:
            #     logger.info("Smoke test finalizado. Deteniendo ejecucion")
            #     break

            # Maneja la sesion para no quemarla
            if i > 0 and i % 50 == 0:
                logger.info("Renovando sesion y limpiando rastros (Auto #%s)", i)
                current_session.close()
                time.sleep(2)
                current_session = get_fresh_session()

            # Checks data car integrity
            car_json = json.loads(line)
            car_temporal = load_new_car(car_json)
            if not car_temporal:
                continue

            auto_oficial = reconcile_auto_state(db_session, car_temporal)

            # Idempotencia: revisamos si el auto ya ha sido procesado hoy
            statement = select(AutoSnapshot).where(
                AutoSnapshot.auto_id == auto_oficial.id,
                AutoSnapshot.captured_at == date.today()
            )
            if db_session.exec(statement).first():
                continue

            inputData = None
            planes_extraidos = []
            plans_observed_at = None
            previous = get_previous_snapshot(db_session=db_session, auto_id=auto_oficial.id, before=date.today())

            if needs_api(car_json['price'], previous):
                # Comenzamos la extraccion de datos financieros
                logger.info("%s Extrayendo datos para el ID: %s, %s, %s", i, auto_oficial.id, auto_oficial.url, car_json['price'])
                time.sleep(random.uniform(1.5, 4)) # Simulamos una demora antes de cada request a la API
                response = api_requester(auto_oficial.id, auto_oficial.url, car_json['price'], session=current_session)

                if response is None:
                    logger.error("No se obtuvo respuesta del servidor en el auto con ID: %s", auto_oficial.id)

                else:
                    data_json = response.json()
                    if 'offers' in data_json:
                        try:
                            paymentPlans = data_json['offers']['paymentPlan']['paymentOptions']['UPFRONT_VALUE']
                            inputData = data_json['offers']['inputData']
                            planes_extraidos = extract_financial_info(auto_oficial.id, paymentPlans)
                            plans_observed_at = date.today()                            

                        except (KeyError, TypeError) as e:
                            logger.warning("No se encontro un llave para el carro: %s. Error: %s", auto_oficial.id, e)

                    else:
                        logger.warning("Auto no disponible: %s", auto_oficial.id)

            elif car_json['price']:
                inputData, planes_extraidos = copy_previous_plan(db_session=db_session, previous=previous)
                plans_observed_at = previous.plans_observed_at

            snapshot = load_snapshot(auto_oficial.id, build_snapshot_data(car_json, inputData))
            if not snapshot:
                continue
            snapshot.plans_observed_at = plans_observed_at

            # snapshot = load_snapshot(auto_oficial.id, build_snapshot_data(car_json, inputData))
            # if not snapshot:
            #     continue

            # El orden importa: la FK de financialplan apunta a autosnapshot
            batch_buffer.append(auto_oficial)
            batch_buffer.append(snapshot)
            for plan in planes_extraidos:
                new_plan = load_financial_plan(auto_oficial.id, plan)
                if new_plan:
                    batch_buffer.append(new_plan)

            if len(batch_buffer) >= BATCH_SIZE:
                logger.info("Buffer lleno %s registros). Guardando batch...", len(batch_buffer))
                save_batch_to_db(batch_buffer, db_session)
                batch_buffer.clear()
            
        if batch_buffer:
            logger.info("Guardando últimos registros pendientes...")
            save_batch_to_db(batch_buffer, db_session)
            logger.info("Proceso Terminado...")


if __name__ == '__main__':
    main()