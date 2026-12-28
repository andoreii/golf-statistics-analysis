"""Read from and write to BigQuery, for everything that runs after dbt."""

import os

from google.cloud import bigquery


def client():
    return bigquery.Client(project=os.environ["GCP_PROJECT"], location="US")


def read(sql):
    return [dict(row) for row in client().query(sql).result()]


def save(table, columns, rows):
    """Replace a table. Columns look like "round_id STRING, adjusted_score INT64"."""
    bq = client()
    bq.create_dataset(table.split(".")[0], exists_ok=True)
    schema = [bigquery.SchemaField(*column.split()) for column in columns.split(", ")]
    job = bq.load_table_from_json(rows, table, job_config=bigquery.LoadJobConfig(
        schema=schema, write_disposition="WRITE_TRUNCATE"))
    print(f"{table}: {job.result().output_rows} rows")
