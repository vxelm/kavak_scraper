# kavak-scraper

[![Tests](https://github.com/vxelm/kavak_scraper/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/vxelm/kavak_scraper/actions/workflows/tests.yml)

A three-stage ETL pipeline that builds a historical dataset of used-car prices and financing terms from Kavak México's public catalog — concurrent crawler → validated parser → API enricher, landing in PostgreSQL.

## The problem

Mexico's used-car market has no public, structured source for pricing, mileage, or financing data. Kavak's catalog is the largest single inventory, but it is a moving target: the same unit can change price between days, get reserved, or disappear entirely, and credit-plan terms are only exposed through a per-vehicle calculator API. Building a historical series requires repeated capture that survives network failures, rate limiting, and layout changes — and re-runs that don't corrupt what was already recorded.


## What it does

- **Concurrent HTML crawling** — `ThreadPoolExecutor` with per-thread `requests.Session` (via `threading.local()`), retry with exponential backoff on 429/5xx (`urllib3.Retry`), rotating User-Agents, and jittered delays between requests ([src/crawler.py](src/crawler.py)).
- **Validated parsing** — BeautifulSoup extracts price, mileage, city, and reservation and discount flags from each listing card; every record passes through a Pydantic schema (`AutoCard`, [src/schemas.py](src/schemas.py)) before it is written to JSONL, with in-run deduplication by car ID ([src/parser.py](src/parser.py)).
- **Incremental financial enrichment** — the enricher calls Kavak's credit-calculator API only for cars that are new, changed price, became available again, or failed on the previous capture; for the rest it copies the plans from the last snapshot. Each plan includes term, monthly payment, interest rate, and insurance ([src/enricher.py](src/enricher.py)).
- **Idempotent persistence** — cars are upserted by ID (`reconcile_auto_state`), and daily snapshots are keyed by `(captured_at, auto_id)`: re-running the enricher on the same day never duplicates a capture.
- **Batched writes** — records accumulate in a buffer and flush to PostgreSQL in batches of `BATCH_SIZE` instead of one commit per row; each record has its own savepoint, so one bad record does not discard the rest of the batch.
- **Centralized file logging** — every pipeline stage logs through one configuration ([src/logger.py](src/logger.py)).

## Architecture

```mermaid
flowchart LR
    K["kavak.com/mx/seminuevos<br/>~280 catalog pages"]
    subgraph S1["Stage 1 — crawler.py"]
        C["ThreadPool ×3<br/>retry + UA rotation"]
    end
    H[("data/raw/html/<br/>TIMESTAMP/pagina_N.html")]
    subgraph S2["Stage 2 — parser.py"]
        P["BeautifulSoup<br/>+ Pydantic validation"]
    end
    J[("data/raw/json/<br/>TIMESTAMP.jsonl")]
    subgraph S3["Stage 3 — enricher.py"]
        E["Credit-calculator API<br/>reconcile + batch insert"]
    end
    DB[("PostgreSQL 15<br/>auto · autosnapshot · financialplan")]
    API["kavak.com/api/…/calculator/:id"]
    K --> C --> H --> P --> J --> E --> DB
    API --> E
```

Each stage persists its output before the next stage begins. Raw HTML is kept on disk so parser bugs can be fixed and re-run without re-crawling; JSONL is kept so the enricher can be re-run (or rate-limited and resumed) without re-parsing. Network failures, parsing failures, and API failures are isolated to their own stage — the same bronze → silver → gold separation used in warehouse pipelines, applied to scraping.

## Design highlights

**Intermediate storage between every stage.** The pipeline never chains extraction and transformation in memory. HTML lands on disk verbatim, parsed records land as JSONL, and only then does enrichment touch the database. The expensive, unrepeatable step (crawling a live catalog at a point in time) is decoupled from the cheap, repeatable ones — a parser regression costs a re-parse, not a lost capture day.

**Validation schema and persistence model are separate classes.** `AutoCard` ([src/schemas.py](src/schemas.py)) is a Pydantic DTO enforcing input rules at the parsing boundary — `price > 0`, `year >= 2000`, `km >= 0`, non-empty ID. `Auto` ([src/models.py](src/models.py)) is the SQLModel table the enricher persists. Scraping rules and storage schema evolve independently; a change to what Kavak renders doesn't ripple into the database layer.

**Idempotent re-runs keyed on `(captured_at, auto_id)`.** Before processing a car, the enricher checks whether an `AutoSnapshot` already exists for that car today ([src/enricher.py](src/enricher.py)). A crashed or repeated run resumes past already-captured cars without duplicating data and without a state file — the database itself is the high-water mark.

**State reconciliation instead of blind insert.** `reconcile_auto_state` fetches the existing `Auto` row and refreshes only the attributes Kavak may correct — URL, mileage, city, details. Everything that changes over time (price, discount, reservation, down-payment bounds) lives in `autosnapshot`, one row per car per day. The `auto` table answers "what is this unit"; `autosnapshot` and `financialplan` answer "what were its price and terms on each capture date".

**Incremental enrichment with traceable copies.** Comparing captures from different days showed that cars with an unchanged price kept identical financing plans, so the enricher copies those plans instead of requesting them again. `plans_observed_at` records when the API actually returned them: if it is earlier than `captured_at`, the plans were copied. This cut daily API calls from about 5,000 to under 800, and run time from about 5 hours to under 1.

**Deliberate network posture per stage.** The crawler isolates one `requests.Session` per thread with `threading.local()` and delegates retry to `urllib3.Retry` (exponential backoff on 429/500/502/503/504). The enricher, which hits an API rather than static pages, instead recycles its session every 50 cars (`get_fresh_session`) to shed accumulated cookies and adds randomized 1.5–4 s delays — two different anti-rate-limiting strategies matched to two different endpoints.

## Tech stack

Python 3.12 · PostgreSQL 15 · SQLModel / SQLAlchemy · Pydantic · BeautifulSoup 4 · requests · Docker Compose · uv

## Getting started

Requirements: Python 3.12+, Docker, [`uv`](https://docs.astral.sh/uv/).

```bash
git clone <repo-url>
cd kavak-scraper
uv sync
```

Create a `.env` file at the project root:

```env
POSTGRES_USER=kavak
POSTGRES_PASSWORD=your_password
POSTGRES_DB=kavak_oltp
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
```

Then run the three stages in order — each one reads the latest output of the previous:

```bash
docker compose up -d           # 1. PostgreSQL warehouse
uv run python -m src.crawler   # 2. Download catalog pages → data/raw/html/
uv run python -m src.parser    # 3. Parse latest HTML → data/raw/json/*.jsonl
uv run python -m src.enricher  # 4. Enrich latest JSONL via API → PostgreSQL
```

Tables are created automatically on the enricher's first run. Logs are written to `logs/kavak_pipeline_<date>.log`.

## Tests

- **Unit tests** cover the parser, the crawler helpers, and the enrichment logic. They use a saved catalog page and a saved API response, so they never call the live site.
- **Integration tests** run against a real PostgreSQL database and check that loading the same data twice creates no duplicates, and that one bad record does not discard its batch.

The integration tests need a separate database, `kavak_test`. Create it once (use the `POSTGRES_USER` from your `.env`):

```bash
docker compose up -d
docker compose exec kavak_oltp createdb -U kavak kavak_test
```

Then run the whole suite:

```bash
uv run pytest
```

GitHub Actions runs the same suite on every push and pull request, with a temporary PostgreSQL service.

## Limitations and future work

This is a personal batch pipeline for market analysis, not a production service with an SLA. Stages are launched manually and scheduling is up to the operator. Natural extensions:

- **Orchestration** — the stages are already independent modules with file/database handoffs, which maps directly onto an Airflow DAG (one task per stage).
- **Retry on the enrichment API** — a failed API call is logged and the car is requested again on the next daily capture. Retrying with backoff within the same run is the next resilience step.
- **Refresh of copied plans** — copied plans do not expire yet; they should be requested again after a few days in case Kavak changes its rates.
- **Monitoring** — logs are file-based; there are no metrics on capture completeness per run.
