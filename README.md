# Where am I losing strokes?

I recorded 367 of my own golf rounds from March 2024 to December 2026, then built a data pipeline, models and a dashboard to answer one question: **what should I practise to lower my scores fastest?**

**[Open the live dashboard](https://andoreii.github.io/golf-statistics-analysis/dashboard/)** · [Tableau version](https://public.tableau.com/app/profile/andrei.fajutagana/viz/golf-dashboard/Scoring) · [Design and decisions](PLAN.md) · [Database diagram](https://andoreii.github.io/golf-statistics-analysis/erd.html) · [Run it yourself](SETUP.md)

[![Bar chart ranking five fixes by strokes saved a round. More up-and-downs saves 2.7 and hitting more greens saves 2.4. The other three save 0.6 or less.](docs/images/practice.jpg)](https://andoreii.github.io/golf-statistics-analysis/dashboard/#practice)

## What I found

- **Practise the short game and shots at the green.** Fixing one in four failed up-and-downs would save about 2.7 strokes a round, and one in four missed greens about 2.4. Each is worth at least four times as much as any other fix I tested. An up-and-down means missing the green but still making par.
- **Almost all my extra strokes come before I reach the green.** Getting there costs 14.5 strokes a round and penalties cost 1.6, while putting gives back 3.6.
- **My misses have a pattern.** Tee shots miss left (34%) far more than right (15%). Shots at the green most often come up short (28%).
- **I am improving.** I averaged 31 over par in my first 12 months and 14 over par in my last 12.

These numbers are from January 2027. The web dashboard updates every week. The Tableau version is a copy from the same day.

[![Two drawn golf holes with a dot for every shot in 100. Half of tee shots reach the fairway and 34% miss left. 41% of shots at the green land on it and 28% are too short.](docs/images/shots.jpg)](https://andoreii.github.io/golf-statistics-analysis/dashboard/#shots)

## How it works

```mermaid
flowchart LR
  A[Round files] --> B[(Postgres)]
  B --> C[(BigQuery)]
  C --> D[dbt models and tests]
  D --> E[Handicap, models, simulator]
  D --> F[Web dashboard]
  E --> F
  D --> G[Tableau workbook]
  E --> G
```

| Step | Built with |
|---|---|
| Check and load every round | Python, PostgreSQL on Supabase |
| Turn it into a tested star schema | BigQuery, dbt, SQL |
| Predict greens and scores, and simulate fixes | scikit-learn, pandas, MLflow |
| Run it all in order | Airflow in Docker |
| Test every change, refresh every Monday | GitHub Actions, pytest |
| Show the answer | JavaScript and SVG, Tableau |

It runs entirely on free tiers.

## What makes the numbers trustworthy

- **Bad data stops at the door.** If one line in a file is wrong, nothing is loaded and every problem is listed.
- **Totals are checked end to end.** The refresh stops before publishing if BigQuery and Postgres disagree.
- **Models have to earn their place.** They learn from earlier rounds and are tested on later ones, against a simple guess. The green model's error (log loss) is 9% lower than the guess, and the score model's average miss is 22% smaller.
- **Small samples are not ranked.** Headlines only name courses and holes I have played at least 10 times.

## Limits

- The practice advice compares my bad holes with my better ones. It shows where strokes go, not what practice guarantees. The savings overlap, so they can't be added together.
- This is not true "strokes gained", which needs the position of every shot.
- Shot details start in April 2026, so the practice and shot results cover 1,629 holes, not all 5,841.
- The simulator matches my average score, but its rounds vary less than my real ones (a spread of 4.1 strokes against 5.4).
- My handicap is my own estimate. 18 rounds use estimated course ratings or slopes.
