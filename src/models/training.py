"""
Step 5b - Model building: splitting, tuning, ablation and calibration.

WHY each piece exists
    Stratified split     Failures are 3.4% of rows; stratifying keeps that rate
                         identical in train, validation and test.
    Grid search + CV     Tuning on cross-validation folds of the training split
                         means the validation and test sets stay untouched.
    PR-AUC as the score  With heavy imbalance, PR-AUC (average precision) rewards
                         ranking real failures at the top; ROC-AUC and accuracy
                         look flattering even for weak models.
    Ablation             Re-running each tuned model on raw features only shows
                         what feature engineering actually bought us.
    Calibration          Sigmoid (Platt) calibration turns scores into honest
                         probabilities, so "30% risk" really means ~30 in 100.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.model_selection import GridSearchCV, StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline

from src.config import RAW_FEATURES, TrainingConfig
from src.features.preprocessing import build_preprocessor
from src.models.candidates import Candidate


@dataclass
class DataSplit:
    train: np.ndarray
    validation: np.ndarray
    test: np.ndarray


@dataclass
class TunedModel:
    candidate: Candidate
    pipeline: Pipeline
    best_params: dict
    cv_scores: np.ndarray
    tuning_seconds: float
    raw_feature_cv: float | None = None


def split_data(y: pd.Series, config: TrainingConfig) -> DataSplit:
    """Stratified train / validation / test split on row positions."""
    positions = np.arange(len(y))
    holdout = config.validation_size + config.test_size

    train, rest = train_test_split(
        positions, test_size=holdout, stratify=y, random_state=config.random_state
    )
    validation, test = train_test_split(
        rest,
        test_size=config.test_size / holdout,
        stratify=y.iloc[rest],
        random_state=config.random_state,
    )
    return DataSplit(train=train, validation=validation, test=test)


def make_pipeline(estimator, feature_columns: list[str]) -> Pipeline:
    """Preprocessing + model in one object, so CV never leaks scaler statistics."""
    return Pipeline([("prep", build_preprocessor(feature_columns)), ("model", clone(estimator))])


def tune(candidate: Candidate, x: pd.DataFrame, y: pd.Series, config: TrainingConfig) -> TunedModel:
    """Grid-search one candidate with stratified K-fold CV, scored on PR-AUC."""
    cv = StratifiedKFold(config.cv_folds, shuffle=True, random_state=config.random_state)
    pipeline = make_pipeline(candidate.estimator, list(x.columns))
    grid = candidate.grid(config.fast)

    started = time.perf_counter()
    if grid:
        search = GridSearchCV(
            pipeline, grid, scoring="average_precision", cv=cv, n_jobs=config.n_jobs, refit=True
        )
        search.fit(x, y)
        best = search.best_estimator_
        params = {k.replace("model__", ""): v for k, v in search.best_params_.items()}
        # Per-fold scores of the winning configuration.
        index = search.best_index_
        scores = np.array([search.cv_results_[f"split{i}_test_score"][index] for i in range(config.cv_folds)])
    else:
        scores = cross_val_score(pipeline, x, y, cv=cv, scoring="average_precision")
        best = pipeline.fit(x, y)
        params = {}
    elapsed = time.perf_counter() - started

    return TunedModel(candidate, best, params, scores, elapsed)


def raw_feature_ablation(tuned: TunedModel, x: pd.DataFrame, y: pd.Series, config: TrainingConfig) -> float:
    """CV PR-AUC of the same tuned model when it only sees the six raw features."""
    cv = StratifiedKFold(config.cv_folds, shuffle=True, random_state=config.random_state)
    estimator = clone(tuned.pipeline.named_steps["model"])
    pipeline = make_pipeline(estimator, RAW_FEATURES)
    return float(cross_val_score(pipeline, x[RAW_FEATURES], y, cv=cv, scoring="average_precision").mean())


def calibrate(tuned: TunedModel, x: pd.DataFrame, y: pd.Series, config: TrainingConfig):
    """
    Wrap the tuned pipeline in sigmoid calibration.

    Calibration is fitted with internal CV on the training data only, so the
    validation set remains free for threshold selection.
    """
    if tuned.candidate.is_baseline:
        return tuned.pipeline  # a constant prior is already "calibrated"

    cv = StratifiedKFold(config.cv_folds, shuffle=True, random_state=config.random_state)
    calibrated = CalibratedClassifierCV(clone(tuned.pipeline), method="sigmoid", cv=cv)
    return calibrated.fit(x, y)
