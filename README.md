# Golf Statistics Analysis

Where am I losing strokes, and what should I practise to lower my scores fastest?

**[See the live dashboard](https://andoreii.github.io/golf-statistics-analysis/dashboard/)**

An end-to-end data project on 300–400 of my own golf rounds since March 2024. See [PLAN.md](PLAN.md) for the full design and [docs/erd.html](docs/erd.html) for the database diagram.

**Status:** the source database (phase 1) and the BigQuery warehouse (phase 2) are built and run from one Airflow trigger (phase 3). GitHub tests every change and refreshes everything from Supabase every week. The handicap, models and simulator (phase 4) are built. The dashboard is built as web pages, published on GitHub Pages, and in Tableau, fed by a Google Sheet and not published yet (phase 5). My 367 real rounds are loaded (phase 6). Everything in `data/sample/` is made up.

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

## Run the statistics and models

```bash
uv run --env-file .env python -m pipeline.handicap
uv run --env-file .env python -m ml
```

| Table in `ml` | What it answers |
|---|---|
| `handicap_history` | What is my unofficial handicap after each finished 18-hole round? |
| `green_hit_predictions` | How likely am I to hit the green from each distance with each club? |
| `hole_score_predictions` | How close can a model get to my score, before I play the hole? |
| `simulation_results` | Which mistakes cost me most, if I fixed one in four of each? |
| `model_metrics` | Did each model beat its simple baseline, and which one was used? |

Models learn from earlier rounds and are checked on later ones. A model that can't beat its baseline isn't used.

## See the dashboard

Open [docs/dashboard/index.html](docs/dashboard/index.html) in a browser. It needs no server, and it is the design the Tableau dashboard follows. The `dashboard` tables behind it are built by `dbt build`.

```bash
uv run --env-file .env python -m pipeline.export docs/dashboard/data.js
```

This refreshes the numbers on the web pages. The live site changes when `docs/dashboard/data.js` is pushed to `main`, which the Monday refresh does by itself when the numbers change. If `GOOGLE_SHEET_ID` is set in `.env`, it also replaces one tab per table in that Google Sheet, which feeds Tableau. Turn on the Google Sheets API in the Google Cloud project, and share the sheet with the service account as an editor.

### Build it in Tableau

The Tableau workbook is written by code: `tableau/charts.py` describes the four pages and `tableau/build.py` turns them into a file Tableau opens.

1. In Tableau Public, connect to the Google Sheet, drag in the `rounds` tab, and save the workbook with File > Save As. This gives the script a working connection to copy.
2. Build the dashboard from it:

```bash
uv run --env-file .env --with tableauhyperapi python -m tableau.build saved-by-tableau.twb golf-dashboard.twbx
```

Titles are worked out inside Tableau, so they change with the data. Tableau files hold my account and sheet ID, so Git ignores them.

## Compare model runs

To compare past runs, start MLflow and open <http://localhost:5000>:

```bash
uv run mlflow ui --backend-store-uri sqlite:///mlruns/mlflow.db
```

## Run everything at once

Airflow runs the load, the warehouse steps and the models in order.

```bash
docker compose --profile airflow up -d --build --wait
```

Open <http://localhost:8080>, choose `golf_pipeline` and trigger it. Pick `data/sample` for both folders to use the made-up rounds. Stop it with `docker compose --profile airflow stop airflow`.

On GitHub, `ci.yml` tests every change. `refresh.yml` rebuilds everything after Supabase every Monday, or when started by hand, and publishes new numbers to the live dashboard. It needs:

| Kind | Name | Value |
|---|---|---|
| Secret | `DATABASE_URL` | Supabase's Session pooler connection string |
| Secret | `GOOGLE_SHEET_ID` | The Google Sheet that feeds Tableau (optional) |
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

1. Convert my own round files. This writes the three course files in `data/courses/` and the three round files in `data/raw/`, which is not in Git:

   ```bash
   uv run python -m pipeline.convert "/path/to/my round files"
   ```

2. Check that `data/clubs.csv` lists every club used.
3. Load them with `uv run --env-file .env python -m pipeline.load`.

Files in another layout can skip step 1: write the six CSVs by hand, with `data/sample/` as a guide. Enter a 9-hole course as 18 holes.

Use an empty database, so sample rounds don't mix with real ones.

- If anything is wrong, nothing is loaded and every problem is listed with its line number.
- Loading again is safe. Corrected rounds are updated, and rounds missing from the files are listed, not deleted.
- A round is identified by its date, course, tee, nine and `round_number`. If you correct one of those, it loads as a new round and the old one is listed for you to delete.
- Dates look like `2025-03-04`. Codes can be written `Out Right` or `out_right`.
