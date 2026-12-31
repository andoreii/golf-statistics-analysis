# Golf Statistics Analysis: Project Plan

**Question this project answers:** Where am I losing strokes, and what should I practise to lower my scores fastest?

**Data:** 300–400 of my own rounds from March 2024 onward, recorded at three levels of detail.

| Period | Tracking level | Recorded per hole |
|---|---|---|
| Mar 2024 – Jun 2025 | `strokes` | Strokes |
| Jun 2025 – Mar 2026 | `putts` | Strokes, putts |
| Apr 2026 onward | `full` | Strokes, putts, first-putt distance, tee shot, approach, penalties |

Some rounds since April 2026 have only strokes and putts, so they count as `putts`.

**Target roles, in order:** Data Analyst, Data Engineer, Data Scientist, ML Engineer.

## 1. Decisions

| Topic | Decision |
|---|---|
| Cost | $0. No service that needs a credit card. |
| Rounds | 9-hole (front or back) and 18-hole. Unfinished rounds are kept and flagged. No scrambles or team formats. |
| Shot results | One code per shot, split into direction and landing spot by a lookup table. |
| "Out" shots | Existing `out_*` codes mean "not playable, reason unknown". New rounds use `water_*`, `ob_*` or `lost_*`. |
| Penalties | Number of penalty strokes, already included in strokes. |
| Par 3s | Have a tee shot result (never `fairway`) and no approach. |
| Par 5s | The approach is the shot meant to reach the green, not the layup. |
| First-putt distance | Optional, recorded from now on. |
| Weather and conditions | Only what I record on recent rounds. No weather API and no backfill. |
| Course data | Taken from my round files. For the tees I played, eight of the eleven courses have an estimated slope, and Southern Links and Ginoza an estimated rating too. Those 18 rounds count towards the handicap. Replace the estimates in `data/courses/tees.csv` when the Japan Golf Association's lookup is back online. |
| Privacy | Public repo and dashboard, with real course names and dates. Raw CSVs and credentials stay out of Git. |

## 2. Architecture

```mermaid
flowchart LR
  A[Round CSVs] --> B[Python loader]
  C[Course CSVs] --> B
  B --> D[(Supabase Postgres)]
  D --> E[Python extract]
  E --> F[(BigQuery raw)]
  F --> G[dbt staging and marts]
  G --> H[Handicap, ML, simulator]
  H --> I[(BigQuery ml)]
  G --> J[Google Sheets]
  I --> J
  J --> K[Tableau Public]
  L[Future iOS app] -.-> D
```

- **Airflow, on my Mac:** runs every step, including loading the CSVs.
- **GitHub Actions, weekly:** runs everything after Supabase and publishes new numbers to the live dashboard. It can't load CSVs because they aren't in Git.
- Both call the same Python and dbt commands, so there is one pipeline, not two.
- Every run rebuilds BigQuery from scratch. The data is tiny, and the sandbox blocks row-level updates and deletes tables after 60 days.

## 3. Tools and why

| Tool | Used for | Why I chose it |
|---|---|---|
| SQL | Transformations and analysis | It is the skill asked for most consistently in data analyst postings. |
| Python + pandas | Loading, extraction, ML | It is the standard language for data work and covers engineering, analysis and ML in one place. |
| PostgreSQL | Source database | It is a widely used relational database whose constraints stop bad golf data at the door. |
| Supabase | Hosting Postgres | Its free tier also provides the login and API features the iOS app will need. |
| BigQuery | Analytics warehouse | It is a major cloud warehouse with a free sandbox that needs no credit card. |
| dbt Core | Data models, tests, documentation | It is the standard tool for version-controlled, tested SQL in modern data teams. |
| Apache Airflow | Pipeline orchestration | It is the orchestrator data engineering job descriptions name most often. |
| Docker | Running Airflow | It lets anyone reviewing the project start the same setup with one command. |
| Git + GitHub | Version control and portfolio | It is how data teams review work and where employers will look at mine. |
| GitHub Actions | Tests and weekly refresh | It gives free automated testing and scheduling for public repositories. |
| scikit-learn | ML models | It is the standard library for tabular ML and suits a dataset of this size. |
| MLflow | Experiment tracking | It is a widely used open-source way to compare and version models. |
| Jupyter | Exploratory analysis | It is where analysts and data scientists commonly show their reasoning next to the results. |
| pytest | Python tests | It is the most common Python test tool and shows the calculations can be trusted. |
| Google Sheets | Feeding the dashboard | It is the only source Tableau Public refreshes automatically. |
| Tableau Public | Dashboard | It is a top-two BI tool in analyst postings, runs on a Mac and publishes for free. |

**Left out on purpose:** Spark, Kafka and Kubernetes (the data is thousands of rows, not billions), Snowflake (free trial only), Power BI (Desktop is Windows-only), deep learning (too little data) and a live prediction API (nothing would call it until the iOS app exists).

## 4. Source database (Postgres)

Full interactive ERD for this and the warehouse: [docs/erd.html](docs/erd.html).

```mermaid
erDiagram
  course ||--o{ course_hole : has
  course ||--o{ tee : has
  tee ||--o{ tee_hole : has
  tee ||--o{ round : "played from"
  round ||--o{ hole_score : has
  shot_result |o--o{ hole_score : "tee and approach result"
  club |o--o{ hole_score : "tee and approach club"
```

Design choices:

- A round stores its tee, not its course. The tee already belongs to one course, so the two can never disagree.
- Par and handicap index belong to the hole. Yardage belongs to the tee and hole together.
- Anything that can be calculated (total score, greens hit, whether a round was finished) is calculated in dbt, never stored here.
- Missing detail is `NULL`, never zero. "Putts not recorded" and "zero putts" are different facts.

The full SQL is in [db/schema.sql](db/schema.sql).

Known limits, accepted for now:

- **One player.** The iOS app will need a `player` table and a `player_id` on `round`.
- **One rating per tee.** If a course is re-rated, old rounds would use the new rating.
- **One par per hole.** A few courses change a hole's par by tee.
- **9-hole courses** are entered as 18 holes, with the second loop as holes 10–18.

## 5. Warehouse (BigQuery)

| Dataset | Contents |
|---|---|
| `raw` | Exact copies of the eight Postgres tables, plus `_loaded_at` |
| `staging` | One cleaned view per raw table |
| `marts` | Star schema for analysis |
| `dashboard` | One small table per chart, for the web pages and Tableau |
| `ml` | Handicap, predictions, simulation results, model metrics |

### Facts

**`marts.fct_hole`**: one row per hole played.

| Group | Columns |
|---|---|
| Keys | `round_id`, `hole_number`, `date_key`, `tee_id`, `tee_result`, `tee_club`, `approach_result`, `approach_club` |
| Recorded | `strokes`, `putts`, `penalties`, `first_putt_distance_ft`, `approach_distance_yds` |
| Calculated | `to_par`, `is_gir`, `is_fairway_hit`, `is_three_putt`, `is_scramble`, `is_tee_shot_out` |
| Strokes lost | `lost_putting`, `lost_penalties`, `lost_reaching_green` |

**`marts.fct_round`**: one row per round.

| Group | Columns |
|---|---|
| Keys | `round_id`, `date_key`, `tee_id` |
| Context | `segment`, `tracking_level`, `weather`, `temperature_f`, `wind_mph`, `course_condition` |
| Completeness | `holes_expected`, `holes_recorded`, `is_complete` |
| Results | `strokes`, `par`, `to_par`, `putts`, `penalties`, `gir_pct`, `fairway_pct`, `three_putts` |

### Dimensions

| Table | One row per | Main columns |
|---|---|---|
| `dim_date` | Day | `date_key`, year, month, season |
| `dim_tee` | Tee | Course name, location, tee name, rating, slope, total yardage |
| `dim_hole` | Tee and hole | Par, handicap index, yardage, yardage band |
| `dim_club` | Club | Name, type, sort order |
| `dim_shot_result` | Result code | Direction, landing spot, playable |

### ML outputs

| Table | One row per |
|---|---|
| `ml.handicap_history` | Finished 18-hole round: differential and index after that round |
| `ml.green_hit_predictions` | Distance and club: chance of hitting the green |
| `ml.hole_score_predictions` | Hole in the test period: predicted and actual strokes |
| `ml.simulation_results` | What-if scenario: strokes saved per round, with a range |
| `ml.model_metrics` | Model and run: scores against the baseline |

### Metric definitions

| Metric | Definition |
|---|---|
| Green in regulation | `strokes - putts <= par - 2` |
| Fairway hit | Tee shot result is `fairway` or `green`, on par 4s and 5s only |
| Three-putt | `putts >= 3` |
| Scramble | Missed the green in regulation, but made par or better. Empty when the green was hit, so its average is the scrambling rate |
| Lost putting | `putts - 2` |
| Lost to penalties | `penalties` |
| Lost reaching the green | `(strokes - putts - penalties) - (par - 2)` |

The three "lost" columns always add up to `to_par`, so every stroke over par is accounted for. They are calculated only for holes where putts and penalties were both recorded. This is **not** true strokes gained, which needs the distance and lie of every shot. A good chip also shows up as better putting. The dashboard will say so.

## 6. Analytics

The design lives in `docs/dashboard/` as web pages, and Tableau follows it. Every chart title states its finding and is worked out from the data. Tableau dashboard pages:

1. **Overview:** scoring trend, handicap trend and best rounds.
2. **Where strokes go:** the three-way strokes-lost split, by par and over time.
3. **Shots and clubs:** miss direction, "Out" rate and greens hit by club and distance.
4. **What to practise:** the simulator's ranked answer to the main question.

One notebook explores the data and states the findings in plain language, with uncertainty ranges.

## 7. Statistics and ML

| Piece | Method | Judged by |
|---|---|---|
| Green-hit model | Logistic regression against gradient boosting | Log loss and calibration, against my overall green-hit rate |
| Hole-score model | Linear model against gradient boosting | Mean absolute error, against my average score by par |
| Round simulator | Fixes one in four of each kind of mistake, and resamples my real rounds 10,000 times to get a range | Whether 10,000 simulated rounds match my real average and score spread |
| Handicap Index | World Handicap System rules, in Python | Worked examples, and my official index if I have one |

Rules that keep results honest:

- Models train on earlier rounds and are tested on later ones. A round is never split between the two.
- The hole-score model uses only what is known before the hole is played.
- Models are chosen by cross-validation on the earlier rounds. The later rounds are only used to check the choice.
- If a model doesn't beat its simple baseline, the project says so and uses the baseline. `ml.model_metrics` marks which one was used.
- The simulator compares bad holes with my own better ones. That suggests where strokes are, not what practice would achieve, and its scenarios overlap.
- I choose clubs for a reason, so the green-hit model shows patterns, not proof that switching clubs would help.

The handicap is unofficial. It leaves out the daily playing-conditions adjustment, the exceptional-score reduction and the caps on upward movement. It is done in Python because each round's score cap depends on the index before it, which is awkward in SQL.

## 8. Data quality

| Where | What it catches |
|---|---|
| Python loader | Unknown courses, tees, clubs or codes. A bad file loads nothing and lists every problem. |
| Postgres | Impossible values, such as more putts than strokes or a fairway on a par 3 |
| dbt tests | Duplicates, broken links, missing course holes, `full` rounds without putts, strokes-lost columns that don't add up |
| dbt warnings | "Out" shots with zero penalties, for me to review |
| pytest | Loader, handicap and simulator calculations |

## 9. Repository layout

```text
docs/erd.html      interactive ERD
docs/dashboard/    the dashboard as web pages, published on GitHub Pages
tableau/           the Tableau workbook, written by code
data/raw/          round CSVs (not in Git)
data/courses/      courses.csv, holes.csv, tees.csv
data/clubs.csv     every club, longest to shortest
data/sample/       made-up rounds for tests and demos
db/schema.sql      the Postgres schema
pipeline/          convert, load, extract, reconcile, handicap, export
ml/                green_hit, hole_score, simulate
mlruns/            MLflow history (not in Git)
dbt/               staging, marts, dashboard, tests
airflow/           one DAG and its Docker image
compose.yml        local Postgres and Airflow
notebooks/         exploratory analysis
tests/             pytest
.github/workflows/ ci.yml, refresh.yml
```

## 10. Build phases

Real CSVs come later, so phases 1–5 are built and tested on clearly labelled made-up rounds in all three formats. Made-up results are never published as mine.

| Phase | Build | Done when |
|---|---|---|
| 0. Prove the free tools (done) | Load, rebuild and test one table in the BigQuery sandbox through dbt | It works with no billing account |
| 1. Source database (built) | Schema, course files, sample rounds, loader | Loading the same file twice changes nothing |
| 2. Warehouse (built) | Extract, dbt models, dbt tests | Totals in BigQuery match Postgres |
| 3. Automation (built) | Airflow DAG, CI, weekly refresh | The full pipeline runs from one trigger |
| 4. Statistics and ML (built) | Handicap, two models, simulator, MLflow | Each is compared with its baseline |
| 5. Dashboard (web version published, Tableau not yet) | Google Sheets export, Tableau pages | The dashboard works on sample data |
| 6. Real data (rounds loaded) | Load my CSVs, fix mismatches, retrain, write findings | The published dashboard answers the main question |

## 11. What I need to provide

- [x] Three round CSVs in `data/raw/`
- [x] Course data in `data/courses/`
- [ ] Free accounts: GitHub, Supabase, Google Cloud, Tableau Public
- [ ] Credentials, entered by me into `.env` and GitHub Secrets

## 12. Risks

| Risk | Response |
|---|---|
| The BigQuery sandbox blocks something dbt needs | Tested in phase 0: loading, replacing and rebuilding tables, views and dbt tests all work without billing. Row-level inserts are blocked, so nothing may use them. The fallback is DuckDB. |
| The sandbox's 10 GiB storage is a lifetime total | Each rebuild should be a few MB at most. Each rebuild with sample data stores about 1.2 MB, so there is room for thousands. |
| Supabase pauses idle projects after about a week | The weekly refresh may not be enough to prevent this, so the README covers restarting it. |
| GitHub stops schedules after 60 days without repo activity | Re-enable from the Actions page. |
| My CSVs don't match the expected layout | Column mapping is kept separate for each of the three files. |
| Full-stats rounds are limited | Simple models, honest baselines and uncertainty ranges. |
