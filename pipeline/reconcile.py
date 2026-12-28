"""Check that the finished BigQuery tables hold the same golf as Postgres.

Usage: python -m pipeline.reconcile
"""

import os
import sys

import psycopg
from google.cloud import bigquery

TOTALS = ["tracking_level", "rounds", "holes", "strokes", "putts", "penalties", "par"]
SELECT = """
    select r.tracking_level, count(distinct h.round_id), count(*), sum(h.strokes),
           sum(h.putts), sum(h.penalties), sum({par})
    from {tables}
    group by 1 order by 1"""
POSTGRES = SELECT.format(par="c.par", tables="""golf.hole_score h
    join golf.round r using (round_id) join golf.tee t using (tee_id)
    join golf.course_hole c on c.course_id = t.course_id and c.hole_number = h.hole_number""")
BY_HOLE = SELECT.format(par="h.strokes - h.to_par",
                        tables="marts.fct_hole h join marts.fct_round r using (round_id)")
BY_ROUND = """
    select tracking_level, count(*), sum(holes_recorded), sum(strokes), sum(putts), sum(penalties), sum(par)
    from marts.fct_round group by 1 order by 1"""


def main():
    bq = bigquery.Client(project=os.environ["GCP_PROJECT"], location="US")
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        expected = [tuple(r) for r in conn.execute(POSTGRES)]
    ok = bool(expected)
    print("Postgres", *(dict(zip(TOTALS, r)) for r in expected), sep="\n  ")
    for name, sql in [("marts.fct_hole", BY_HOLE), ("marts.fct_round", BY_ROUND)]:
        found = [tuple(r) for r in bq.query(sql).result()]
        print(name, "matches" if found == expected else f"DIFFERS: {found}")
        ok = ok and found == expected
    if not ok:
        sys.exit("BigQuery and Postgres do not agree.")


if __name__ == "__main__":
    main()
