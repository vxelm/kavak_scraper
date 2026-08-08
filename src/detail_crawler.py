"""Crawler individual: recorre auto por auto el feed JSON de Kavak.

    https://www.kavak.com/api/feeds/mx/catalog/{id}

"""

import argparse
import json
import logging
import random
import sys
import time
from datetime import datetime
from glob import glob
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import requests
from requests.adapters import HTTPAdapter

from src import settings
from src.crawler import generate_retry_strategy
from src.logger import setup_logging

logger = logging.getLogger(__name__)


FEED_API = "https://www.kavak.com/api/feeds/mx/catalog"

MIN_DELAY = 1.5
MAX_DELAY = 4.0

# Cada cuantos autos se tira la sesion y se levanta otra con UA y cookies nuevas.
SESSION_ROTATION = 50
ROTATION_PAUSE = 2

MAX_CONSECUTIVE_FAILURES = 10

# Espera cuando Kavak responde 429 sin cabecera Retry-After.
DEFAULT_COOLDOWN = 60


def get_listing_json_path() -> str:
    """Ultimo JSONL del listado. Busca primero en la ruta nueva por etapa y cae
    al historico de la raiz, que es donde vive lo capturado antes de separarlas."""
    files = sorted(glob(f"{settings.LISTING_JSON_DIR}/*.jsonl"))
    if files:
        return files[-1]

    files = sorted(glob(f"{settings.RAW_JSON_DIR}/*.jsonl"))
    if not files:
        logger.error("No hay JSONL de listado en %s ni en %s",
                     settings.LISTING_JSON_DIR, settings.RAW_JSON_DIR)
        sys.exit()

    logger.warning("Sin JSONL en %s, usando el historico: %s",
                   settings.LISTING_JSON_DIR, files[-1])
    return files[-1]


def load_targets(json_path: str) -> List[Tuple[str, str]]:
    """Extrae los pares (id, url) del listado. Unico dato que este modulo toma
    del pipeline original: el resto lo entrega el feed."""
    targets: Dict[str, str] = {}

    with open(json_path, 'r', encoding='utf-8') as f:
        for n, line in enumerate(f, 1):
            try:
                car = json.loads(line)
                auto_id = str(car['id'])
                targets[auto_id] = car.get('url') or ''
            except (json.JSONDecodeError, KeyError) as e:
                logger.warning("Linea %s del listado ilegible: %s", n, e)

    logger.info("%s autos objetivo leidos de %s", len(targets), json_path)
    return list(targets.items())


def get_run_file(resume: bool) -> Path:
    """JSONL de la corrida. Por defecto reutiliza el de hoy para que un corte
    a mitad de las ~6 horas no obligue a repetir lo ya descargado."""
    if resume:
        hoy = datetime.now().strftime('%Y_%m_%d')
        previos = sorted(settings.DETAIL_JSON_DIR.glob(f"{hoy}-*.jsonl"))
        if previos:
            logger.info("Reanudando corrida existente: %s", previos[-1].name)
            return previos[-1]

    run_file = settings.DETAIL_JSON_DIR / f"{datetime.now().strftime('%Y_%m_%d-%Hh_%Mm')}.jsonl"
    logger.info("Corrida nueva: %s", run_file.name)
    return run_file


def load_done_ids(run_file: Path) -> set:
    """Ids ya descargados en este JSONL. Tolera una ultima linea truncada: si el
    proceso murio a media escritura, esa linea se descarta y el auto se repite."""
    done = set()
    if not run_file.exists():
        return done

    with open(run_file, 'r', encoding='utf-8') as f:
        for n, line in enumerate(f, 1):
            try:
                done.add(str(json.loads(line)['stockId']))
            except (json.JSONDecodeError, KeyError):
                logger.warning("Linea %s de %s ilegible, se reintentara ese auto", n, run_file.name)

    if done:
        logger.info("%s autos ya descargados en la corrida", len(done))
    return done


def get_fresh_session() -> requests.Session:
    """Sesion nueva con UA rotatorio y reintentos con backoff sobre 429 y 5xx."""
    session = requests.Session()
    adapter = HTTPAdapter(max_retries=generate_retry_strategy())
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update({
        'Accept': 'application/json',
        'Accept-Language': 'es-MX,es;q=0.9',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
        'User-Agent': random.choice(settings.USER_AGENTS),
    })
    return session


def cooldown_seconds(response: requests.Response) -> int:
    """Respeta Retry-After cuando Kavak lo manda; si no, espera el default."""
    raw = response.headers.get('Retry-After')
    if raw:
        try:
            return max(1, int(float(raw)))
        except ValueError:
            pass
    return DEFAULT_COOLDOWN


def fetch_detail(session: requests.Session, auto_id: str, url: str) -> Tuple[str, Optional[dict]]:
    """Pide la ficha de un auto.

    Devuelve (estado, payload) donde estado es 'ok', 'ausente' (404: vendido o
    despublicado, no es un fallo) o 'fallo'.
    """
    target_url = f"{FEED_API}/{auto_id}"

    # El Referer imita la navegacion real: la ficha del propio auto, resuelta
    # con ?id= para no caer en la colision de slug del listado.
    headers = {'Referer': f"{url}?id={auto_id}"} if url else {}

    try:
        response = session.get(target_url, headers=headers, timeout=settings.REQUEST_TIMEOUT)

        # 204 con cuerpo vacio es como Kavak dice que el auto ya no se vende;
        # significa lo mismo que el 404 y no debe contar como fallo, o una racha
        # de autos entregados dispararia el cortacircuitos sin haber bloqueo.
        if response.status_code in (204, 404) or not response.content:
            logger.info("Auto %s ya no esta publicado (HTTP %s)", auto_id, response.status_code)
            return 'ausente', None

        if response.status_code == 429:
            espera = cooldown_seconds(response)
            logger.warning("429 en el auto %s. Enfriando %ss", auto_id, espera)
            time.sleep(espera)
            return 'fallo', None

        response.raise_for_status()
        return 'ok', response.json()

    # requests.JSONDecodeError hereda de RequestException, asi que va primero
    # o nunca se alcanza.
    except requests.exceptions.JSONDecodeError as e:
        logger.error("El auto %s respondio algo que no es JSON: %s", auto_id, e)
        return 'fallo', None

    except requests.exceptions.RequestException as e:
        logger.warning("Fallo la peticion del auto %s: %s", auto_id, e)
        return 'fallo', None


def append_to_jsonl(handle, payload: dict) -> None:
    """Agrega una linea y la baja a disco. El flush por auto cuesta microsegundos
    frente a los ~3.5s de cada iteracion, y permite seguir el JSONL con tail -f."""
    try:
        handle.write(json.dumps(payload, ensure_ascii=False) + '\n')
        handle.flush()

    except Exception as e:
        logger.error("Error escribiendo en disco: %s", e)
        raise


def main(limit: Optional[int] = None, resume: bool = True, shuffle: bool = True) -> None:
    setup_logging()

    targets = load_targets(get_listing_json_path())
    run_file = get_run_file(resume)
    done = load_done_ids(run_file)

    # Orden aleatorio: recorrer 6k ids de forma secuencial dibuja un patron de
    # enumeracion muy visible del lado del servidor.
    if shuffle:
        random.shuffle(targets)

    if limit:
        targets = targets[:limit]
        logger.info("Limitado a %s autos", limit)

    session = get_fresh_session()
    conteo = {'ok': 0, 'ausente': 0, 'fallo': 0, 'saltado': 0}
    consecutivos = 0
    pedidos = 0

    logger.info("Iniciando crawler de detalle sobre %s autos...", len(targets))

    with open(run_file, 'a', encoding='utf-8') as f:
        for i, (auto_id, url) in enumerate(targets):
            if auto_id in done:
                conteo['saltado'] += 1
                continue

            if pedidos and pedidos % SESSION_ROTATION == 0:
                logger.info("Renovando sesion (auto #%s de la corrida)", pedidos)
                session.close()
                time.sleep(ROTATION_PAUSE)
                session = get_fresh_session()

            time.sleep(random.uniform(MIN_DELAY, MAX_DELAY))
            estado, payload = fetch_detail(session, auto_id, url)
            pedidos += 1
            conteo[estado] += 1

            if estado == 'ok':
                append_to_jsonl(f, payload)
                done.add(auto_id)
                consecutivos = 0
                logger.info("%s/%s Guardado el auto %s", i + 1, len(targets), auto_id)

            elif estado == 'fallo':
                consecutivos += 1
                if consecutivos >= MAX_CONSECUTIVE_FAILURES:
                    logger.error(
                        "%s fallos seguidos. Abortando para no insistir contra un bloqueo. "
                        "Lo descargado se conserva; relanzar reanuda donde quedo.",
                        consecutivos
                    )
                    break

            else:  # ausente
                consecutivos = 0

    session.close()
    logger.info(
        "Crawler de detalle terminado. ok=%s ausentes=%s fallos=%s saltados=%s | destino: %s",
        conteo['ok'], conteo['ausente'], conteo['fallo'], conteo['saltado'], run_file
    )


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Crawler individual del feed de detalle de Kavak")
    parser.add_argument('--limit', type=int, default=None,
                        help="Numero maximo de autos a pedir. Util para una muestra antes de la corrida completa")
    parser.add_argument('--new-run', action='store_true',
                        help="Fuerza un JSONL nuevo en vez de reanudar el de hoy")
    parser.add_argument('--no-shuffle', action='store_true',
                        help="Recorre los ids en el orden del JSONL")
    args = parser.parse_args()

    main(limit=args.limit, resume=not args.new_run, shuffle=not args.no_shuffle)
