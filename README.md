# Signal to Service Layer — Django Refactoring Project

A practical Django project showing why signals are a bad idea for business logic, and how to fix that with a simple service layer.

---

## What's this about?

When you first learn Django signals, they feel like magic. You hook a function to `post_save`, and it automatically runs whenever a model is saved. Clean, decoupled, no extra code in your views.

The problem is that magic tends to bite you later.

This project walks through exactly that: we start by using a signal to keep `UserStats` in sync whenever an `Order` is created. It works fine at first. Then we discover it silently breaks when you use `bulk_create()` or `QuerySet.update()`. Then we fix it the right way — with a plain service function that's explicit, testable, and actually reliable.

---

## Project layout

```
signal_project/      # Django settings and URL config
orders/
  models.py          # Order and UserStats models
  services.py        # create_order() — the service layer
  views.py           # Simple health check view
  apps.py            # AppConfig (signal import removed in Phase 3)
  migrations/        # Database migrations
  management/
    commands/
      benchmark_updates.py   # Benchmarks signal vs service approach
  tests/
    test_signals.py   # Tests that prove signals break with bulk ops
    test_services.py  # Tests for the service layer
```

---

## Requirements

- Python 3.11+
- Docker and Docker Compose (for the full setup)
- Or just Python locally if you want to run tests without Docker

---

## Running with Docker

This is the easiest way. Docker handles the database automatically.

**Step 1 — copy the env file:**

```bash
cp .env.example .env
```

The defaults in `.env.example` work fine for local development, no changes needed.

**Step 2 — build and start:**

```bash
docker-compose up --build
```

This starts PostgreSQL, waits for it to be healthy, runs migrations, and starts Django on port 8000.

**Step 3 — check it's running:**

Open [http://localhost:8000](http://localhost:8000) and you should see `OK`.

**To stop:**

```bash
docker-compose down
```

---

## Running the tests

**With Docker (recommended):**

```bash
docker-compose exec app python manage.py test --verbosity=2
```

**Locally without Docker** (uses SQLite so no database needed):

```bash
# Windows
$env:USE_SQLITE="1"; .\venv\Scripts\python manage.py test --verbosity=2

# Mac/Linux
USE_SQLITE=1 python manage.py test --verbosity=2
```

You should see 3 tests pass:

- `test_bulk_update_bypasses_signal` — creates orders with `bulk_create` and `QuerySet.update()`, then proves the signal never fired and stats are wrong
- `test_create_order_service` — calls `create_order()` and checks both the Order and UserStats are correct
- `test_signal_is_disconnected` — creates an order directly and confirms UserStats is NOT updated, proving the signal is gone

---

## Running the benchmark

This command times two approaches to creating 1000 orders:

1. The signal way — individual `Order.objects.create()` calls, each triggering a signal that does a SELECT + UPDATE on UserStats (N+1 problem)
2. The service way — `bulk_create()` for all orders, then a single `UPDATE` with F() expressions

**With Docker:**

```bash
docker-compose exec app python manage.py benchmark_updates
```

**Locally:**

```bash
# Run migrate first if you haven't already
$env:USE_SQLITE="1"; .\venv\Scripts\python manage.py migrate
$env:USE_SQLITE="1"; .\venv\Scripts\python manage.py benchmark_updates
```

Example output:

```
Signal approach time: 3.8421s
Optimized service time: 0.0487s
Speedup factor: 78.89x
```

The signal approach is slow because it makes 2000 extra database queries (one SELECT + one UPDATE per order). The service approach does it in 2 queries total.

---

## Why signals → service layer?

Three reasons signals don't work well for business logic:

**1. Bulk operations skip them entirely.**
`QuerySet.update()` and `bulk_create()` go straight to SQL. They don't call `.save()`, so your signal never fires. Your stats silently go out of sync.

**2. The logic is invisible.**
When someone reads `Order.objects.create(...)`, they have no idea it also updates a UserStats row somewhere else. That hidden side effect makes debugging a nightmare.

**3. Tests get messy.**
Since signals are global, you have to manually connect and disconnect them in every test that touches orders, or tests start interfering with each other.

The service layer (`create_order()` in `services.py`) fixes all three. It's one function, it does what its name says, it's wrapped in `transaction.atomic()` so both the order and stats are saved together or not at all, and it's straightforward to test.

---

## Environment variables

See `.env.example` for all variables. The important ones:

| Variable | What it's for |
|---|---|
| `SECRET_KEY` | Django secret key |
| `DEBUG` | `1` for development, `0` for production |
| `POSTGRES_DB` | Database name |
| `POSTGRES_USER` | Database user |
| `POSTGRES_PASSWORD` | Database password |
| `DB_HOST` | Database host (`db` when using Docker) |
| `DB_PORT` | Database port (default `5432`) |
| `USE_SQLITE` | Set to `1` to use SQLite locally instead of PostgreSQL |
