"""Copy every golf table from Postgres into the BigQuery raw dataset, replacing what was there.

Usage: python -m pipeline.extract
"""

import os
from datetime import datetime, timezone

import psycopg
from google.cloud import bigquery

TABLES = ["course", "course_hole", "tee", "tee_hole", "club", "shot_result", "round", "hole_score"]
TYPES = {"int2": "INT64", "int4": "INT64", "text": "STRING", "uuid": "STRING",
         "numeric": "NUMERIC", "date": "DATE", "bool": "BOOL"}


def main():
    bq = bigquery.Client(project=os.environ["GCP_PROJECT"], location="US")
    bq.create_dataset("raw", exists_ok=True)
    loaded_at = datetime.now(timezone.utc).isoformat()
    jobs = {}
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        # One snapshot for all tables, so holes can't arrive without their round.
        conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
        conn.read_only = True
        for table in TABLES:
            cur = conn.execute(f"select * from golf.{table}")
            schema = [bigquery.SchemaField(c.name, TYPES[conn.adapters.types[c.type_code].name])
                      for c in cur.description]
            schema.append(bigquery.SchemaField("_loaded_at", "TIMESTAMP"))
            names = [f.name for f in schema]
            rows = [dict(zip(names, [v if v is None or isinstance(v, (int, str)) else str(v)
                                     for v in row] + [loaded_at])) for row in cur]
            jobs[table] = bq.load_table_from_json(rows, f"raw.{table}", job_config=bigquery.LoadJobConfig(
                schema=schema, write_disposition="WRITE_TRUNCATE"))
    for table, job in jobs.items():
        print(f"raw.{table}: {job.result().output_rows} rows")


if __name__ == "__main__":
    main()
