# War Assets Tracker API

FastAPI-based API server for tracking war equipment and systems data, with
automated scraping from Oryx and from a maintained daily-losses spreadsheet.

## Features

- FastAPI with async support
- PostgreSQL database with SQL migrations
- Automated data scraping from Oryx (per-loss detail) and a maintained Google
  Sheet (daily historical series back to 2022-02-24)
- Scheduled daily imports (1 PM)
- RESTful API endpoints matching the NestJS version
- Docker Compose setup for easy development

## The WAT suite

```
oryx-wat-scraper ─┐                    ┌─ uruwat  (PyPI, Python client)
                  ├─→  wat  (this API) ┤
gsheets-wat-scraper ┘                  └─ watts   (npm, TypeScript client)
                                                        │
                                                  wat-dashboard
```

| Repo | Role |
| --- | --- |
| [oryx-wat-scraper](https://github.com/WAT-Suite/oryx-wat-scraper) | Scrapes Oryx: per-loss detail with evidence links |
| [gsheets-scraper](https://github.com/WAT-Suite/gsheets-scraper) | Scrapes the maintained sheet: daily series since 2022-02-24 |
| **wat** | Stores both, serves the REST API |
| [uruwat](https://github.com/WAT-Suite/uruwat) | Python client |
| [watts](https://github.com/WAT-Suite/watts) | TypeScript client |
| [wat-dashboard](https://github.com/WAT-Suite/wat-dashboard) | React dashboard, built on `watts` |

### Release order

The packages depend on each other, so a release pass has to go bottom-up —
each step must be on its registry before the next can install:

1. `oryx-wat-scraper` and `gsheets-wat-scraper` → PyPI
2. `wat` (depends on both)
3. `watts` → npm, and `uruwat` → PyPI (independent of each other)
4. `wat-dashboard` (depends on `watts`; run `npm install` and commit the
   refreshed lockfile once `watts` is published)

## Setup

### Prerequisites

- Python 3.11+
- [uv](https://github.com/astral-sh/uv) package manager
- Docker and Docker Compose

### Installation

1. Install dependencies using uv:
```bash
uv sync
```

2. Create a `.env` file (copy from `.env.example`):
```bash
cp .env.example .env
```

3. Update `.env` with your database credentials if needed.

4. Start the database and application:
```bash
docker-compose up -d
```

The application will:
- Run database migrations on startup
- Start the FastAPI server on port 8000
- Schedule daily data imports at 1 PM

## API Documentation

Once the server is running, visit:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Endpoints

### Equipments
- `POST /api/stats/equipments/{country}` - Get equipment data by country
  - Query filters: `types` (array), `date` (array with [start_date, end_date])
- `POST /api/stats/equipments` - Get total equipment data
  - Query filters: `country` (string), `types` (array)
- `GET /api/stats/equipment-types` - Get equipment types

### Systems
- `POST /api/stats/systems/{country}` - Get system data by country
  - Query filters: `systems` (array), `status` (array), `date` (array with [start_date, end_date])
- `POST /api/stats/systems` - Get total system data
  - Query filters: `country` (string), `systems` (array)
- `GET /api/stats/system-types` - Get system types

### Daily losses (historical series)
- `POST /api/stats/daily-losses/{country}` - Raw rows of the daily historical series
  - Query filters: `metrics` (array), `date` (array with [start_date, end_date])
  - `{country}` accepts `russia`, `ukraine`, or `all` (no country filter)
- `POST /api/stats/daily-losses/{country}/series` - The same data, grouped into
  one plot-ready series per country/metric
- `GET /api/stats/daily-loss-metrics` - Get available metrics

### Import
- `POST /api/import/daily-losses` - Manually trigger daily series import (new dates only)
- `POST /api/import/equipments` - Manually trigger equipment import (new dates only)
- `POST /api/import/all-equipments` - Manually trigger all equipment totals import
- `POST /api/import/systems` - Manually trigger system import (new dates only)
- `POST /api/import/all-systems` - Manually trigger all system totals import
- `POST /api/import/all` - Import all new data (new dates only)
- `POST /api/import/historical` - Import all historical data (ignores existing dates)

## Development

### Pre-commit Hooks

This project uses pre-commit hooks to ensure code quality. Install and set up:

```bash
# Install pre-commit
uv sync --dev

# Install git hooks
uv run pre-commit install

# Run pre-commit on all files
uv run pre-commit run --all-files
```

The hooks will automatically run on `git commit` and check:
- Code formatting (black)
- Linting (ruff)
- Type checking (mypy)
- YAML/JSON/TOML validation
- Trailing whitespace and end-of-file fixes

### Running migrations manually

```bash
python scripts/run_migrations.py
```

### Importing data

To populate the database on first-time setup:

```bash
python scripts/import_historical_data.py
```

This script will:
- Import equipment data by category, and equipment totals
- Import individual system losses, and system totals
- Import the full daily historical series from the Google Sheet

**Note**: Regular imports (via API or scheduled) only import dates that don't
already exist in the database. The script above ignores existing dates and
re-imports everything.

> **On "historical" data:** Oryx publishes a *current snapshot*, not a
> time series — it lists losses documented to date, with no per-loss date. The
> scraper stamps everything it finds with the date it ran, so the equipment and
> system tables only cover today; their history accumulates as the scheduled
> daily import runs.
>
> The real backfill comes from
> [gsheets-scraper](https://github.com/WAT-Suite/gsheets-scraper), which reads a
> maintained spreadsheet of daily totals going back to 2022-02-24. It populates
> the `daily_loss` table, served by the
> [daily losses endpoints](#daily-losses-historical-series). Chart history
> against those.

## Data model

Oryx nests losses as `country -> category -> model -> entry`, e.g.
`Russia -> Tanks -> T-62M -> (1, destroyed)`. The two middle levels map onto the
two halves of this API:

| Table | Level | Example | Grain |
| --- | --- | --- | --- |
| `equipment` | category | `Tanks` | one row per country/category/date |
| `all_equipment` | category | `Tanks` | one row per country/category |
| `system` | model | `T-62M` | one row per documented loss, with evidence URL |
| `all_system` | model | `T-62M` | one row per country/model |
| `daily_loss` | metric | `tanks` | one row per country/date/metric |

The `EquipmentType` enum lists categories, so equipment endpoints filter on
`"Tanks"`; the systems endpoints filter on model names like `"T-62M"`.

`system.origin` (country of origin) is not published by Oryx and is stored
empty.

### The two data sources

| | Oryx | Google Sheet |
| --- | --- | --- |
| Package | `oryx-wat-scraper` | `gsheets-wat-scraper` |
| Shape | running snapshot, no per-loss date | daily time series |
| Covers | every documented loss, with evidence links | daily totals per category |
| Feeds | `equipment`, `all_equipment`, `system`, `all_system` | `daily_loss` |
| History | accumulates going forward only | back to 2022-02-24 |

`daily_loss` is stored long-format — `(country, date, metric, value)` — because
the sheet has ~50 columns and grows, and a keyed series is what charting wants.
Its metric vocabulary is deliberately kept separate from `EquipmentType`: several
sheet columns are roll-ups (`armor`) or ambiguous against Oryx's categories
(`antiair` spans both anti-aircraft guns and SAM systems), so mapping one onto
the other would invent precision the source does not have.

Metrics that belong to no single side — `ratio_ru_ua` and the UNHCR refugee
figures — are stored under country `all`.

### Running the server locally (without Docker)

```bash
# Activate virtual environment
source .venv/bin/activate  # or `uv run` prefix commands

# Run migrations
python scripts/run_migrations.py

# Start server
uvicorn main:app --reload
```

### Running tests

```bash
# Run all tests
uv run pytest

# Run with coverage
uv run pytest --cov=app --cov-report=term-missing

# Run only unit tests
uv run pytest -m "not integration"
```

### Running CI checks locally

```bash
# Format code
uv run black --check .

# Lint code
uv run ruff check .

# Type check
uv run mypy app --ignore-missing-imports

# Run tests
uv run pytest --cov=app --cov-report=xml --cov-report=term-missing -m "not integration"
```

## Project Structure

```
war-assets-tracker/
├── app/
│   ├── __init__.py
│   ├── database.py          # Database configuration
│   ├── models.py            # SQLAlchemy models
│   ├── schemas.py           # Pydantic schemas
│   ├── enums.py             # Enumerations
│   ├── scraper.py           # Oryx scraper adapter
│   ├── gsheets.py           # Google Sheets scraper adapter
│   ├── routers/             # API routes
│   │   ├── equipments.py
│   │   ├── systems.py
│   │   └── import.py
│   └── services/            # Business logic
│       ├── equipments_service.py
│       └── systems_service.py
├── migrations/              # SQL migration files
│   └── 001_initial_schema.sql
├── scripts/
│   ├── run_migrations.py         # Migration runner
│   └── import_historical_data.py # Historical data import script
├── main.py                  # FastAPI application
├── pyproject.toml           # Project dependencies
├── docker-compose.yml       # Docker setup
└── Dockerfile              # Application container
```

## Data Updates

The system uses **incremental updates** (upserts) instead of full data replacement:
- ✅ **New records are inserted** when they don't exist
- ✅ **Existing records are updated** based on unique constraints
- ✅ **No data deletion** - only updates changed records
- ✅ **Smart date filtering** - only imports data for dates that don't exist in the database
- ✅ **Live data scraping** - uses `oryx-wat-scraper` library to scrape directly from Oryx blog
- ✅ **Efficient updates** - scheduled imports only process new dates, not existing ones

Unique constraints for upsert operations:
- `Equipment`: (country, type, date) - Updates existing records for same country/type/date
- `AllEquipment`: (country, type) - Updates totals for same country/type
- `System`: (country, system, url, date) - Updates specific system instances
- `AllSystem`: (country, system) - Updates totals for same country/system

## Query Filters

All endpoints support filtering:

### Date Filters
- ✅ **Fully supported** on equipment and system endpoints
- Format: `["YYYY-MM-DD", "YYYY-MM-DD"]` (start date, end date)
- Example: `{"date": ["2023-01-01", "2023-12-31"]}`
- Available on:
  - `POST /api/stats/equipments/{country}` - Filter equipment by date range
  - `POST /api/stats/systems/{country}` - Filter systems by date range
- Validation: Start date must be before or equal to end date

### Other Filters
- **Equipment types**: Filter by equipment type (e.g., "Tanks", "Aircraft")
- **Systems**: Filter by system name
- **Status**: Filter by status (destroyed, abandoned, captured, damaged)
- **Country**: Filter by country (ukraine, russia, all)

## Notes

- Data is automatically imported daily at 1 PM via APScheduler
- Migrations run automatically on container startup
- The scraper uses `oryx-wat-scraper` library to scrape directly from the Oryx blog
- All endpoints match the NestJS API structure for compatibility
- Updates are incremental - only new dates are imported (existing dates are skipped)
- Use `scripts/import_historical_data.py` for initial data population
- Regular imports only fetch new data, making them fast and efficient
