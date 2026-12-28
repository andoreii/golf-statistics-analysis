# Golf Statistics Analysis

Where am I losing strokes, and what should I practise to lower my scores fastest?

An end-to-end data project on 300–400 of my own golf rounds since March 2024. See [PLAN.md](PLAN.md) for the full design and [docs/erd.html](docs/erd.html) for the database diagram.

**Status:** the source database (phase 1) and the BigQuery warehouse (phase 2) are built and run from one Airflow trigger (phase 3). Supabase is connected and GitHub tests every change. The weekly refresh is not switched on yet. Everything in `data/sample/` is made up.

## Run it

You need [uv](https://docs.astral.sh/uv/) and Docker.

```bash
cp .env.example .env
docker compose up -d --wait
uv run --env-file .env python -m pipeline.load data/sample data/sample
uv run pytest
```

The database creates its tables the first time it starts. After changing `db/schema.sql`, recreate it with `docker compose down -v`, which deletes the local data, then start it again.

## Build the warehouse

You need a Google Cloud project without billing, and a service account key with the BigQuery Data Editor and BigQuery Job User roles. Put the key's path and the project ID in `.env`.

```bash
uv run --env-file .env python -m pipeline.extract
uv run --env-file .env dbt build --project-dir dbt --profiles-dir dbt
uv run --env-file .env python -m pipeline.reconcile
```

1. `extract` copies the eight Postgres tables into the `raw` dataset.
2. `dbt build` creates the `staging` views and the `marts` star schema, and runs every test.
3. `reconcile` fails if the finished tables don't add up to the same totals as Postgres.

Every run replaces everything. Tables expire 60 days after the last run.

## Run everything at once

Airflow runs the load and all three warehouse steps in order.

```bash
docker compose --profile airflow up -d --build --wait
```

Open <http://localhost:8080>, choose `golf_pipeline` and trigger it. Pick `data/sample` for both folders to use the made-up rounds. Stop it with `docker compose --profile airflow stop airflow`.

On GitHub, `ci.yml` tests every change. `refresh.yml` rebuilds the warehouse from Supabase every Monday, or when started by hand. It needs:

| Kind | Name | Value |
|---|---|---|
| Secret | `DATABASE_URL` | Supabase's Session pooler connection string |
| Variable | `GCP_PROJECT` | Google Cloud project ID |
| Variable | `GCP_SERVICE_ACCOUNT` | Service account email |
| Variable | `GCP_WORKLOAD_IDENTITY_PROVIDER` | Full provider name, for Google's keyless sign-in |

If the refresh stops working:

- **Supabase paused the project** after about a week without use: restore it from the Supabase dashboard.
- **GitHub turned the schedule off** after 60 days without repository activity: enable it again on the Actions page.

## Use Supabase

1. Create a free project, then run `db/schema.sql` once in its SQL Editor.
2. Set `DATABASE_URL` in `.env` to its Session pooler connection string. Every command, and Airflow, then uses Supabase instead of the local database.

The tables are in their own `golf` schema with row level security on, so Supabase's public API can't reach them.

## Load real data

1. Fill in `courses.csv`, `holes.csv` and `tees.csv` in `data/courses/`. Use `data/sample/` as a guide. Enter a 9-hole course as 18 holes.
2. Check that `data/clubs.csv` lists every club you use.
3. Put `rounds_strokes.csv`, `rounds_putts.csv` and `rounds_full.csv` in `data/raw/`, with one row per hole. That folder is not in Git.
4. Run `uv run --env-file .env python -m pipeline.load`.

Use an empty database, so sample rounds don't mix with real ones.

- If anything is wrong, nothing is loaded and every problem is listed with its line number.
- Loading again is safe. Corrected rounds are updated, and rounds missing from the files are listed, not deleted.
- A round is identified by its date, course, tee, nine and `round_number`. If you correct one of those, it loads as a new round and the old one is listed for you to delete.
- Dates look like `2025-03-04`. Codes can be written `Out Right` or `out_right`.
