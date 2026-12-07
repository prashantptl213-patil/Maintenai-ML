"""
Failure-mode diagnostics.

The main model answers "will this machine fail?". These secondary models
answer "if so, what kind of failure does it look like?" - useful for telling
the technician where to look first.

One Random Forest per mode, trained only on the training split. Modes with
too few training examples are skipped, and each model is graded on the test
split so the dashboard can mark unreliable ones (random failures, by
definition, cannot be predicted from sensors).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score, roc_auc_score

from src.config import FAILURE_MODES
from src.models.training import make_pipeline

MIN_POSITIVES = 15
RELIABLE_PR_AUC = 0.5


def train_mode_models(
    x_train: pd.DataFrame,
    labels_train: pd.DataFrame,
    x_test: pd.DataFrame,
    labels_test: pd.DataFrame,
    random_state: int = 42,
    n_jobs: int = -1,
) -> tuple[dict, list[dict]]:
    """Return ({mode: fitted model}, [per-mode evaluation rows])."""
    models, summary = {}, []

    for code, name in FAILURE_MODES.items():
        positives = int(labels_train[code].sum())
        row = {"mode": code.upper(), "name": name, "train_positives": positives}

        if positives < MIN_POSITIVES:
            summary.append({**row, "status": "skipped", "reason": f"fewer than {MIN_POSITIVES} examples"})
            continue

        forest = RandomForestClassifier(
            n_estimators=200,
            min_samples_leaf=2,
            class_weight="balanced_subsample",
            random_state=random_state,
            n_jobs=n_jobs,
        )
        model = make_pipeline(forest, list(x_train.columns)).fit(x_train, labels_train[code])
        proba = model.predict_proba(x_test)[:, 1]
        y_test = labels_test[code].to_numpy()

        pr_auc = float(average_precision_score(y_test, proba)) if y_test.sum() else float("nan")
        roc_auc = float(roc_auc_score(y_test, proba)) if 0 < y_test.sum() < len(y_test) else float("nan")
        reliable = bool(np.isfinite(pr_auc) and pr_auc >= RELIABLE_PR_AUC)

        models[code] = model
        summary.append(
            {
                **row,
                "status": "reliable" if reliable else "indicative only",
                "test_positives": int(y_test.sum()),
                "pr_auc": pr_auc,
                "roc_auc": roc_auc,
                "reliable": reliable,
            }
        )

    return models, summary
