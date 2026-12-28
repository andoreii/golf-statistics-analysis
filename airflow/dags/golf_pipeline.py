"""Every step, from CSV files to model results. Trigger it after adding rounds."""

from datetime import timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG, Param

BIN = "/home/airflow/golf/.venv/bin"

with DAG(
    dag_id="golf_pipeline",
    schedule=None,  # GitHub Actions does the weekly refresh; this one follows new CSV files
    max_active_runs=1,
    default_args={"cwd": "/project", "append_env": True,
                  "retries": 1, "retry_delay": timedelta(seconds=30)},
    params={
        "courses_dir": Param("data/courses", enum=["data/courses", "data/sample"]),
        "rounds_dir": Param("data/raw", enum=["data/raw", "data/sample"]),
    },
    doc_md=__doc__,
):
    load = BashOperator(
        task_id="load_csvs_into_postgres",
        bash_command=f'{BIN}/python -m pipeline.load "$COURSES" "$ROUNDS"',
        env={"COURSES": "{{ params.courses_dir }}", "ROUNDS": "{{ params.rounds_dir }}"},
        retries=0,  # a bad file stays bad
    )
    extract = BashOperator(task_id="copy_postgres_to_bigquery",
                           bash_command=f"{BIN}/python -m pipeline.extract")
    dbt = BashOperator(task_id="dbt_build",
                       bash_command=f"{BIN}/dbt build --project-dir dbt --profiles-dir dbt")
    reconcile = BashOperator(task_id="reconcile_totals",
                             bash_command=f"{BIN}/python -m pipeline.reconcile")

    handicap = BashOperator(task_id="handicap", bash_command=f"{BIN}/python -m pipeline.handicap")
    models = BashOperator(task_id="models_and_simulator", bash_command=f"{BIN}/python -m ml")

    export = BashOperator(task_id="export_to_google_sheets", bash_command=f"{BIN}/python -m pipeline.export")

    load >> extract >> dbt >> reconcile >> [handicap, models] >> export
