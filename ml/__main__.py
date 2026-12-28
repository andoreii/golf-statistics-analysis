"""Train and compare the models, run the simulator, and save the results to BigQuery.

Usage: python -m ml
"""

import os

os.environ.setdefault("MLFLOW_TRACKING_URI", "sqlite:///mlruns/mlflow.db")

from ml import green_hit, hole_score, simulate
from pipeline.warehouse import save

metrics = [row for step in (green_hit, hole_score, simulate) for row in step.main()]
save("ml.model_metrics", "model_name STRING, run_id STRING, metric STRING, value FLOAT64, "
     "baseline_value FLOAT64, is_used BOOL", metrics)
