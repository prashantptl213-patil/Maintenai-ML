"""
End-to-end training pipeline.

    python -m src.pipeline                 # full run, reproduces reports/
    python -m src.pipeline --fast          # tiny grids, for smoke tests / CI
    python -m src.pipeline --help          # all options

Each numbered step lives in its own module; this file only wires them
together, logs progress, and saves two kinds of output:

    artifacts/model.joblib   everything the API needs to serve predictions
    reports/                 one JSON per step + REPORT.md for humans
"""

from __future__ import annotations

import argparse
import logging
import os
import platform
import time
import warnings
from datetime import UTC, datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn

from src import __version__
from src.config import (
    ENGINEERED_FEATURES,
    FAILURE_MODES,
    NUMERIC_FEATURES,
    RAW_FEATURES,
    TARGET,
    TrainingConfig,
)
from src.data.cleaning import clean_data, validate_features
from src.data.eda import explore
from src.data.ingestion import describe_raw_data, load_raw_data
from src.features.engineering import add_engineered_features, feature_report
from src.models import evaluation as ev
from src.models.candidates import get_candidates
from src.models.failure_modes import train_mode_models
from src.models.training import calibrate, raw_feature_ablation, split_data, tune
from src.reporting import write_reports

log = logging.getLogger("maintenai")

# joblib probes physical CPU cores with `wmic`, which newer Windows builds no
# longer ship. The fallback (logical cores) is fine, so hide the noisy warning -
# here, and via PYTHONWARNINGS for the worker processes joblib spawns.
_CORE_WARNING = "Could not find the number of physical cores"
warnings.filterwarnings("ignore", message=_CORE_WARNING)
os.environ.setdefault("PYTHONWARNINGS", f"ignore:{_CORE_WARNING}:UserWarning")


def _banner(step: int, title: str) -> None:
    log.info("")
    log.info("=" * 64)
    log.info("STEP %d  %s", step, title.upper())
    log.info("=" * 64)


def run_pipeline(config: TrainingConfig) -> dict:
    started = time.perf_counter()
    cost_fn, cost_fp = config.cost_false_negative, config.cost_false_positive

    # ------------------------------------------------------------------ #
    # Step 1 - collect
    # ------------------------------------------------------------------ #
    _banner(1, "Data collection")
    raw = load_raw_data(config.data_path)
    step1 = describe_raw_data(raw, config.data_path)
    log.info("Loaded %s rows x %s columns from %s", f"{len(raw):,}", raw.shape[1], config.data_path)

    # ------------------------------------------------------------------ #
    # Step 2 - clean
    # ------------------------------------------------------------------ #
    _banner(2, "Cleaning")
    clean, step2 = clean_data(raw)
    processed_path = Path(config.processed_path)
    processed_path.parent.mkdir(parents=True, exist_ok=True)
    clean.to_csv(processed_path, index=False)
    log.info("Clean table saved to %s", processed_path)
    for finding in step2["findings"]:
        log.info("  - %s", finding)

    # ------------------------------------------------------------------ #
    # Step 3 - explore
    # ------------------------------------------------------------------ #
    _banner(3, "Exploratory data analysis")
    step3 = explore(clean)
    for finding in step3["findings"]:
        log.info("  - %s", finding)

    # ------------------------------------------------------------------ #
    # Step 4 - engineer features and split
    # ------------------------------------------------------------------ #
    _banner(4, "Feature engineering")
    step4 = feature_report(clean, config.random_state)
    x = add_engineered_features(validate_features(clean))
    y = clean[TARGET]
    split = split_data(y, config)

    x_train, y_train = x.iloc[split.train], y.iloc[split.train]
    x_val, y_val = x.iloc[split.validation], y.iloc[split.validation]
    x_test, y_test = x.iloc[split.test], y.iloc[split.test]

    step4["split"] = {
        name: {"rows": int(len(idx)), "failures": int(y.iloc[idx].sum()), "failure_rate": float(y.iloc[idx].mean())}
        for name, idx in (("train", split.train), ("validation", split.validation), ("test", split.test))
    }
    for finding in step4["findings"][:2]:
        log.info("  - %s", finding)
    log.info("  - Split: %s", ", ".join(f"{k} {v['rows']}" for k, v in step4["split"].items()))

    # ------------------------------------------------------------------ #
    # Step 5 - build and compare models
    # ------------------------------------------------------------------ #
    _banner(5, "Model building")
    candidates = get_candidates(config.random_state, config.n_jobs)
    results = []

    for candidate in candidates:
        tuned = tune(candidate, x_train, y_train, config)
        if not candidate.is_baseline:
            tuned.raw_feature_cv = raw_feature_ablation(tuned, x_train, y_train, config)
        model = calibrate(tuned, x_train, y_train, config)

        val_proba = model.predict_proba(x_val)[:, 1]
        threshold, threshold_curve = ev.choose_threshold(y_val, val_proba, cost_fn, cost_fp)
        test_proba = model.predict_proba(x_test)[:, 1]

        results.append(
            {
                "candidate": candidate,
                "tuned": tuned,
                "model": model,
                "threshold": threshold,
                "threshold_curve": threshold_curve,
                "test_proba": test_proba,
                "validation": ev.classification_metrics(y_val, val_proba, threshold, cost_fn, cost_fp),
                "test": ev.classification_metrics(y_test, test_proba, threshold, cost_fn, cost_fp),
            }
        )
        log.info(
            "  %-32s CV PR-AUC %.3f +/- %.3f   test PR-AUC %.3f   (%.1fs)",
            candidate.name,
            tuned.cv_scores.mean(),
            tuned.cv_scores.std(),
            results[-1]["test"]["pr_auc"],
            tuned.tuning_seconds,
        )

    # Selection uses cross-validation on the training split ONLY. Test
    # numbers are reported for transparency but play no part in the choice.
    contenders = [r for r in results if not r["candidate"].is_baseline]
    best = max(contenders, key=lambda r: r["tuned"].cv_scores.mean())
    runner_up = sorted(contenders, key=lambda r: r["tuned"].cv_scores.mean())[-2]
    log.info("  Selected: %s", best["candidate"].name)

    step5 = _model_building_report(results, best, runner_up, config)

    # ------------------------------------------------------------------ #
    # Step 6 - evaluate the selected model in depth
    # ------------------------------------------------------------------ #
    _banner(6, "Evaluation")
    step6 = _evaluation_report(results, best, x_test, y_test, clean.iloc[split.test]["type"], config)

    labels = clean[list(FAILURE_MODES)]
    mode_models, mode_summary = train_mode_models(
        x_train, labels.iloc[split.train], x_test, labels.iloc[split.test], config.random_state, config.n_jobs
    )
    step6["failure_modes"] = mode_summary
    for finding in step6["findings"]:
        log.info("  - %s", finding)

    # ------------------------------------------------------------------ #
    # Persist
    # ------------------------------------------------------------------ #
    reference_frame = clean.iloc[split.train]
    report = {
        "meta": {
            "version": __version__,
            "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "runtime_seconds": round(time.perf_counter() - started, 1),
            "python": platform.python_version(),
            "scikit_learn": sklearn.__version__,
            "fast_mode": config.fast,
            "random_state": config.random_state,
            "costs": {"false_negative": cost_fn, "false_positive": cost_fp},
        },
        "summary": {
            "selected_model": best["candidate"].name,
            "selected_key": best["candidate"].key,
            "threshold": best["threshold"],
            "records": int(len(clean)),
            "failures": int(y.sum()),
            "test": best["test"],
        },
        "steps": [step1, step2, step3, step4, step5, step6],
    }

    bundle = {
        "model": best["model"],
        "model_name": best["candidate"].name,
        "threshold": best["threshold"],
        "feature_columns": RAW_FEATURES + ENGINEERED_FEATURES,
        "mode_models": mode_models,
        "mode_reliability": {m["mode"].lower(): m.get("reliable", False) for m in mode_summary},
        "reference": {
            column: {
                "mean": float(reference_frame[column].mean()),
                "std": float(reference_frame[column].std()),
                "median": float(reference_frame[column].median()),
                "p01": float(reference_frame[column].quantile(0.01)),
                "p99": float(reference_frame[column].quantile(0.99)),
            }
            for column in NUMERIC_FEATURES
        },
        "type_reference": str(reference_frame["type"].mode().iloc[0]),
        "report": report,
    }

    artifacts = Path(config.artifacts_dir)
    artifacts.mkdir(parents=True, exist_ok=True)
    temporary = artifacts / "model.joblib.tmp"
    joblib.dump(bundle, temporary)
    os.replace(temporary, artifacts / "model.joblib")  # atomic swap: the API never sees half a file

    write_reports(report, Path(config.reports_dir))
    log.info("")
    log.info("Done in %.0fs. Model -> %s | Reports -> %s", report["meta"]["runtime_seconds"],
             artifacts / "model.joblib", config.reports_dir)
    return report


# --------------------------------------------------------------------------- #
# Report builders
# --------------------------------------------------------------------------- #


def _model_building_report(results, best, runner_up, config: TrainingConfig) -> dict:
    rows = []
    for r in results:
        c, t = r["candidate"], r["tuned"]
        rows.append(
            {
                "key": c.key,
                "name": c.name,
                "family": c.family,
                "is_baseline": c.is_baseline,
                "why": c.why,
                "strengths": c.strengths,
                "weaknesses": c.weaknesses,
                "best_params": {k: (v if v is not None else "None") for k, v in t.best_params.items()},
                "search_space_size": (
                    int(np.prod([len(v) for v in c.grid(config.fast).values()])) if c.grid(config.fast) else 1
                ),
                "cv_pr_auc_mean": float(t.cv_scores.mean()),
                "cv_pr_auc_std": float(t.cv_scores.std()),
                "cv_fold_scores": t.cv_scores.round(4).tolist(),
                "raw_features_cv_pr_auc": t.raw_feature_cv,
                "feature_engineering_gain": (
                    float(t.cv_scores.mean() - t.raw_feature_cv) if t.raw_feature_cv is not None else None
                ),
                "tuning_seconds": round(t.tuning_seconds, 1),
                "threshold": r["threshold"],
                "validation": r["validation"],
                "test": r["test"],
                "selected": c.key == best["candidate"].key,
            }
        )

    linear = next(r for r in rows if r["key"] == "logistic_regression")
    gains = [r for r in rows if r["feature_engineering_gain"] is not None]
    biggest_gain = max(gains, key=lambda r: r["feature_engineering_gain"])
    best_row = next(r for r in rows if r["selected"])
    baseline = next(r for r in rows if r["is_baseline"])

    return {
        "step": 5,
        "title": "Model building",
        "why": (
            "Different model families encode different assumptions about the data. Comparing "
            "four of them on equal terms - same folds, same metric, same tuning budget - lets "
            "the evidence choose, not habit."
        ),
        "how": [
            f"Stratified 60/20/20 split; all tuning uses {config.cv_folds}-fold CV on the training split.",
            "Grid search per model, optimising PR-AUC (average precision).",
            "Class imbalance handled with balanced class weights (no synthetic oversampling).",
            "Ablation: each tuned model re-scored on raw features only.",
            "Selected model wrapped in sigmoid calibration so its probabilities are honest.",
            "Selection rule: highest mean CV PR-AUC - the test set plays no part.",
        ],
        "candidates": rows,
        "selected": best["candidate"].key,
        "selection_reason": (
            f"{best['candidate'].name} has the highest cross-validated PR-AUC "
            f"({best_row['cv_pr_auc_mean']:.3f} +/- {best_row['cv_pr_auc_std']:.3f}), ahead of "
            f"{runner_up['candidate'].name} ({runner_up['tuned'].cv_scores.mean():.3f})."
        ),
        "findings": [
            f"Every model clears the baseline PR-AUC of {baseline['cv_pr_auc_mean']:.3f} "
            "(the failure rate) by a wide margin.",
            f"Winner: {best_row['name']} - CV PR-AUC {best_row['cv_pr_auc_mean']:.3f}.",
            f"Feature engineering helps {biggest_gain['name']} most: "
            f"{biggest_gain['raw_features_cv_pr_auc']:.3f} -> {biggest_gain['cv_pr_auc_mean']:.3f} "
            f"(+{biggest_gain['feature_engineering_gain']:.3f}).",
            f"Logistic Regression reaches {linear['cv_pr_auc_mean']:.3f}: the engineered features let a linear model "
            "see some of the physics, but the threshold-shaped failure rules still favour trees.",
        ],
    }


def _evaluation_report(results, best, x_test, y_test, test_types, config: TrainingConfig) -> dict:
    cost_fn, cost_fp = config.cost_false_negative, config.cost_false_positive
    proba = best["test_proba"]
    threshold = best["threshold"]
    metrics = best["test"]

    failures = int(y_test.sum())
    healthy = int(len(y_test) - failures)
    do_nothing = failures * cost_fn
    inspect_all = healthy * cost_fp
    model_cost = metrics["expected_cost"]
    cm = metrics["confusion_matrix"]

    comparison_curves = {
        r["candidate"].key: {"name": r["candidate"].name, **ev.curves(y_test, r["test_proba"])}
        for r in results
        if not r["candidate"].is_baseline
    }

    return {
        "step": 6,
        "title": "Evaluation",
        "why": (
            "A single score hides the trade-offs that matter in a plant. We measure ranking "
            "quality, decision quality at a cost-optimal threshold, probability calibration, "
            "statistical uncertainty and money - all on data the model has never seen."
        ),
        "how": [
            "Choose the alert threshold on the validation split by minimising expected cost.",
            "Score the held-out test split exactly once.",
            "Bootstrap the test set 500 times for 95% confidence intervals.",
            "Check calibration with a reliability curve and the Brier score.",
            "Explain with permutation importance (PR-AUC drop when a feature is shuffled).",
            "Check recall per product type and train per-failure-mode diagnostic models.",
        ],
        "model": best["candidate"].name,
        "threshold": threshold,
        "test_metrics": metrics,
        "confidence_intervals": ev.bootstrap_intervals(y_test, proba, threshold, seed=config.random_state),
        "threshold_curve": best["threshold_curve"],
        "curves": comparison_curves,
        "reliability": ev.reliability(y_test, proba),
        "importance": ev.feature_importance(best["model"], x_test, y_test, config.random_state, config.n_jobs),
        "by_type": ev.metrics_by_group(y_test, proba, pd.Series(test_types.to_numpy()), threshold),
        "business": {
            "test_failures": failures,
            "test_healthy": healthy,
            "cost_do_nothing": do_nothing,
            "cost_inspect_everything": inspect_all,
            "cost_with_model": model_cost,
            "saving_vs_do_nothing": do_nothing - model_cost,
            "saving_share": (do_nothing - model_cost) / do_nothing if do_nothing else 0.0,
        },
        "findings": [
            f"On {len(y_test):,} unseen machines the model catches {cm['tp']} of {failures} failures "
            f"(recall {metrics['recall']:.0%}) with {cm['fp']} false alarms (precision {metrics['precision']:.0%}).",
            f"PR-AUC {metrics['pr_auc']:.3f}, ROC-AUC {metrics['roc_auc']:.3f}, Brier {metrics['brier']:.4f} "
            "- strong ranking and well-calibrated probabilities.",
            f"Cost-optimal threshold is {threshold:.3f}, far below 0.5: a missed failure costs "
            f"{cost_fn / cost_fp:.0f}x a false alarm, so the model should err towards alerting.",
            f"Expected cost {model_cost:,.0f} vs {do_nothing:,.0f} with no model and {inspect_all:,.0f} "
            f"for inspecting everything - saving {(do_nothing - model_cost) / do_nothing:.0%}.",
            f"Accuracy is {metrics['accuracy']:.1%}, but remember a do-nothing model scores "
            f"{healthy / len(y_test):.1%}; recall and PR-AUC are the honest measures.",
        ],
    }


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #


def main() -> None:
    defaults = TrainingConfig()
    parser = argparse.ArgumentParser(description="Train and evaluate MaintenAI end to end.")
    parser.add_argument("--data", type=Path, default=defaults.data_path, help="raw AI4I CSV")
    parser.add_argument("--processed", type=Path, default=defaults.processed_path, help="where to save the clean table")
    parser.add_argument("--artifacts", type=Path, default=defaults.artifacts_dir, help="model output folder")
    parser.add_argument("--reports", type=Path, default=defaults.reports_dir, help="report output folder")
    parser.add_argument("--fn-cost", type=float, default=defaults.cost_false_negative, help="cost of a missed failure")
    parser.add_argument("--fp-cost", type=float, default=defaults.cost_false_positive, help="cost of a false alarm")
    parser.add_argument("--fast", action="store_true", help="small grids for quick smoke runs")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s", datefmt="%H:%M:%S")
    run_pipeline(
        TrainingConfig(
            data_path=args.data,
            processed_path=args.processed,
            artifacts_dir=args.artifacts,
            reports_dir=args.reports,
            cost_false_negative=args.fn_cost,
            cost_false_positive=args.fp_cost,
            fast=args.fast,
        )
    )


if __name__ == "__main__":
    main()
