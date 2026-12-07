"""Steps 5-6: model building, evaluation and the end-to-end pipeline."""

import json

import joblib
import numpy as np
import pandas as pd

from src.config import TrainingConfig
from src.models.evaluation import choose_threshold, classification_metrics, expected_cost
from src.models.training import split_data


def test_split_is_stratified_and_disjoint():
    y = pd.Series([1] * 60 + [0] * 940)
    split = split_data(y, TrainingConfig())
    parts = [split.train, split.validation, split.test]

    assert sum(len(p) for p in parts) == len(y)
    assert len(set(np.concatenate(parts))) == len(y)
    for part in parts:
        assert abs(y.iloc[part].mean() - 0.06) < 0.01


def test_expected_cost_counts_both_error_types():
    y_true = np.array([1, 1, 0, 0])
    alert = np.array([1, 0, 1, 0])  # one miss, one false alarm
    assert expected_cost(y_true, alert, cost_fn=100, cost_fp=1) == 101


def test_threshold_prefers_catching_failures_when_misses_are_expensive():
    y = np.array([0] * 90 + [1] * 10)
    proba = np.concatenate([np.linspace(0, 0.3, 90), np.linspace(0.2, 0.9, 10)])
    cheap_misses, _ = choose_threshold(y, proba, cost_fn=1, cost_fp=10)
    costly_misses, _ = choose_threshold(y, proba, cost_fn=100, cost_fp=1)
    assert costly_misses < cheap_misses


def test_metrics_on_perfect_model():
    y = np.array([0, 0, 1, 1])
    metrics = classification_metrics(y, np.array([0.1, 0.2, 0.8, 0.9]), 0.5, 10, 1)
    assert metrics["recall"] == 1.0 and metrics["precision"] == 1.0
    assert metrics["confusion_matrix"] == {"tn": 2, "fp": 0, "fn": 0, "tp": 2}


def test_pipeline_end_to_end(trained_artifacts):
    config, report = trained_artifacts

    # Six steps, in order, each with why / how / findings.
    assert [s["step"] for s in report["steps"]] == [1, 2, 3, 4, 5, 6]
    for step in report["steps"]:
        assert step["why"] and step["how"] and step["findings"]

    # Four real candidates plus the baseline; a real model must beat the baseline.
    candidates = report["steps"][4]["candidates"]
    assert len([c for c in candidates if not c["is_baseline"]]) == 4
    baseline = next(c for c in candidates if c["is_baseline"])
    selected = next(c for c in candidates if c["selected"])
    assert selected["cv_pr_auc_mean"] > baseline["cv_pr_auc_mean"]

    # Artifacts written.
    bundle = joblib.load(config.artifacts_dir / "model.joblib")
    assert {"model", "threshold", "reference", "mode_models", "report"} <= set(bundle)
    for name in ["01_data_collection.json", "06_evaluation.json", "pipeline_report.json", "REPORT.md"]:
        assert (config.reports_dir / name).exists()
    json.loads((config.reports_dir / "pipeline_report.json").read_text(encoding="utf-8"))
