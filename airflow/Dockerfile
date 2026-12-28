FROM apache/airflow:slim-3.4.1-python3.12
# The project gets its own environment, so dbt and Airflow can't fight over versions.
COPY --chown=airflow:0 pyproject.toml uv.lock /home/airflow/golf/
RUN uv sync --project /home/airflow/golf --frozen --no-dev --no-cache
