"""
Step 6 - Evaluation.

WHY
    A model is only useful if we know (a) how well it ranks risk, (b) whether
    its probabilities can be trusted, and (c) what happens in money terms when
    it fires an alert. Each of those needs a different measurement.

HOW
    Threshold        Chosen on the *validation* split by minimising expected
                     cost (missed failures x 50k + false alarms x 2k). 0.5 is
                     almost never the right cut-off on imbalanced data.
    Ranking          PR-AUC (primary) and ROC-AUC.
    Decisions        Precision, recall, F1 and the confusion matrix at the
                     chosen threshold.
    Probabilities    Brier score and a reliability (calibration) curve.
    Uncertainty      Bootstrap 95% confidence intervals on the test set.
    Explanation      Permutation importance: how much PR-AUC drops when one
                     feature is shuffled.
    Fairness check   Recall and precision per product type.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)

from src.config import FEATURE_LABELS

# Fine steps at the low end, where cost-optimal thresholds for rare failures
# usually sit, and coarser steps above.
THRESHOLD_GRID = np.round(
    np.unique(np.concatenate([np.arange(0.001, 0.05, 0.001), np.arange(0.05, 0.991, 0.005)])), 3
)


def expected_cost(y_true, y_alert, cost_fn: float, cost_fp: float) -> float:
    y_true = np.asarray(y_true).astype(bool)
    y_alert = np.asarray(y_alert).astype(bool)
    missed = np.sum(y_true & ~y_alert)
    false_alarms = np.sum(~y_true & y_alert)
    return float(missed * cost_fn + false_alarms * cost_fp)


def choose_threshold(y_true, proba, cost_fn: float, cost_fp: float) -> tuple[float, dict]:
    """Pick the threshold with the lowest expected cost; also return the full curve."""
    y_true = np.asarray(y_true)
    costs, recalls, precisions, alerts = [], [], [], []
    for t in THRESHOLD_GRID:
        alert = proba >= t
        costs.append(expected_cost(y_true, alert, cost_fn, cost_fp))
        recalls.append(float(recall_score(y_true, alert, zero_division=0)))
        precisions.append(float(precision_score(y_true, alert, zero_division=0)))
        alerts.append(int(alert.sum()))

    best = int(np.argmin(costs))
    curve = {
        "threshold": THRESHOLD_GRID.tolist(),
        "cost": costs,
        "recall": recalls,
        "precision": precisions,
        "alerts": alerts,
    }
    return float(THRESHOLD_GRID[best]), curve


def classification_metrics(y_true, proba, threshold: float, cost_fn: float, cost_fp: float) -> dict:
    """Everything needed to judge one model at one threshold."""
    y_true = np.asarray(y_true)
    alert = proba >= threshold
    has_both = len(np.unique(y_true)) == 2
    tn, fp, fn, tp = confusion_matrix(y_true, alert, labels=[0, 1]).ravel()
    return {
        "pr_auc": float(average_precision_score(y_true, proba)) if has_both else None,
        "roc_auc": float(roc_auc_score(y_true, proba)) if has_both else None,
        "precision": float(precision_score(y_true, alert, zero_division=0)),
        "recall": float(recall_score(y_true, alert, zero_division=0)),
        "f1": float(f1_score(y_true, alert, zero_division=0)),
        "accuracy": float(accuracy_score(y_true, alert)),
        "brier": float(brier_score_loss(y_true, proba)),
        "expected_cost": expected_cost(y_true, alert, cost_fn, cost_fp),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def _downsample(*arrays, points: int = 150):
    """Thin out long curves so reports stay small while keeping their shape."""
    n = len(arrays[0])
    if n <= points:
        return [np.asarray(a).round(4).tolist() for a in arrays]
    index = np.unique(np.linspace(0, n - 1, points).astype(int))
    return [np.asarray(a)[index].round(4).tolist() for a in arrays]


def curves(y_true, proba) -> dict:
    """Precision-recall and ROC curves for plotting."""
    precision, recall, _ = precision_recall_curve(y_true, proba)
    fpr, tpr, _ = roc_curve(y_true, proba)
    recall_d, precision_d = _downsample(recall, precision)
    fpr_d, tpr_d = _downsample(fpr, tpr)
    return {"pr": {"recall": recall_d, "precision": precision_d}, "roc": {"fpr": fpr_d, "tpr": tpr_d}}


# Bin edges for the reliability curve. Most machines score near zero, so the
# low end is finely split and the rare high-risk region gets wider bins.
RELIABILITY_EDGES = np.array([0, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.4, 0.6, 0.8, 1.0001])


def reliability(y_true, proba) -> dict:
    """Mean predicted vs observed failure rate per probability bin (empty bins skipped)."""
    y_true = np.asarray(y_true)
    bins = np.digitize(proba, RELIABILITY_EDGES[1:-1])
    predicted, observed, counts = [], [], []
    for b in np.unique(bins):
        mask = bins == b
        predicted.append(float(proba[mask].mean()))
        observed.append(float(y_true[mask].mean()))
        counts.append(int(mask.sum()))
    return {"predicted": predicted, "observed": observed, "count": counts}


def bootstrap_intervals(y_true, proba, threshold: float, n_boot: int = 500, seed: int = 42) -> dict:
    """95% bootstrap confidence intervals for the headline test metrics."""
    rng = np.random.default_rng(seed)
    y_true = np.asarray(y_true)
    collected = {"pr_auc": [], "roc_auc": [], "recall": [], "precision": []}

    for _ in range(n_boot):
        sample = rng.integers(0, len(y_true), len(y_true))
        y_s, p_s = y_true[sample], proba[sample]
        if len(np.unique(y_s)) < 2:
            continue
        alert = p_s >= threshold
        collected["pr_auc"].append(average_precision_score(y_s, p_s))
        collected["roc_auc"].append(roc_auc_score(y_s, p_s))
        collected["recall"].append(recall_score(y_s, alert, zero_division=0))
        collected["precision"].append(precision_score(y_s, alert, zero_division=0))

    return {
        name: {"low": float(np.percentile(values, 2.5)), "high": float(np.percentile(values, 97.5))}
        for name, values in collected.items()
    }


def feature_importance(model, x: pd.DataFrame, y, seed: int = 42, n_jobs: int = -1) -> list[dict]:
    """Permutation importance on held-out data, measured as PR-AUC drop."""
    result = permutation_importance(
        model, x, y, scoring="average_precision", n_repeats=10, random_state=seed, n_jobs=n_jobs
    )
    rows = [
        {
            "feature": column,
            "label": FEATURE_LABELS.get(column, column),
            "importance": float(result.importances_mean[i]),
            "std": float(result.importances_std[i]),
        }
        for i, column in enumerate(x.columns)
    ]
    return sorted(rows, key=lambda r: r["importance"], reverse=True)


def metrics_by_group(y_true, proba, groups: pd.Series, threshold: float) -> list[dict]:
    """Recall/precision per product type - a quick check the model isn't blind to a segment."""
    y_true = pd.Series(np.asarray(y_true), index=groups.index)
    proba = pd.Series(proba, index=groups.index)
    out = []
    for group in sorted(groups.unique()):
        mask = groups == group
        alert = proba[mask] >= threshold
        out.append(
            {
                "group": group,
                "rows": int(mask.sum()),
                "failures": int(y_true[mask].sum()),
                "recall": float(recall_score(y_true[mask], alert, zero_division=0)),
                "precision": float(precision_score(y_true[mask], alert, zero_division=0)),
            }
        )
    return out
