"""
Prediction logic, kept separate from the HTTP layer so it is easy to test.

Explanations ("drivers") use a simple, honest what-if: for each input we put
back a typical training value and see how far the probability moves. That is
a local sensitivity check - it is not SHAP and it does not prove causation.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src.config import ARTIFACTS_DIR, FAILURE_MODES, FEATURE_LABELS, NUMERIC_FEATURES, RAW_FEATURES
from src.data.cleaning import validate_features
from src.features.engineering import add_engineered_features

# (lower bound, level, advice) - the first matching band wins.
RISK_BANDS = [
    (0.60, "critical", "Stop and inspect before the next run. Check the likely failure mode first."),
    (0.25, "high", "Schedule an inspection this shift and avoid heavy load until checked."),
    (0.00, "elevated", "Above the alert threshold - plan an inspection at the next opportunity."),
]
LOW_ADVICE = "Below the alert threshold - continue routine monitoring. This is not a safety clearance."


class ModelNotReady(RuntimeError):
    """Raised when no trained model bundle is available."""


def model_path() -> Path:
    return Path(os.getenv("MODEL_PATH", ARTIFACTS_DIR / "model.joblib"))


@lru_cache(maxsize=1)
def load_bundle() -> dict:
    """
    Load the trained bundle once and keep it in memory.

    Only ever load bundles produced by this project's own pipeline - joblib
    files can execute arbitrary code when unpickled.
    """
    path = model_path()
    if not path.exists():
        raise ModelNotReady(f"No model at {path}. Run `python -m src.pipeline` first.")
    return joblib.load(path)


def reload_bundle() -> dict:
    load_bundle.cache_clear()
    return load_bundle()


def classify_risk(probability: float, threshold: float) -> tuple[str, str]:
    if probability < threshold:
        return "low", LOW_ADVICE
    for lower, level, advice in RISK_BANDS:
        if probability >= lower:
            return level, advice
    return "elevated", RISK_BANDS[-1][2]  # unreachable, keeps type-checkers happy


def _out_of_range(row: pd.Series, reference: dict) -> list[str]:
    """Inputs outside the 1st-99th percentile band of the training data."""
    return [
        FEATURE_LABELS[c]
        for c in NUMERIC_FEATURES
        if not reference[c]["p01"] <= row[c] <= reference[c]["p99"]
    ]


def _drivers(raw_row: pd.DataFrame, probability: float, bundle: dict) -> list[dict]:
    """What-if sensitivity: swap each input for a typical value and re-score."""
    variants = []
    for column in RAW_FEATURES:
        variant = raw_row.copy()
        variant[column] = bundle["type_reference"] if column == "type" else bundle["reference"][column]["median"]
        variants.append(variant)

    counterfactual = bundle["model"].predict_proba(add_engineered_features(pd.concat(variants)))[:, 1]

    drivers = []
    for column, alternative in zip(RAW_FEATURES, counterfactual, strict=True):
        reference = bundle["type_reference"] if column == "type" else round(bundle["reference"][column]["median"], 2)
        value = raw_row[column].iloc[0]
        drivers.append(
            {
                "feature": column,
                "label": FEATURE_LABELS[column],
                "value": value if isinstance(value, str) else float(value),
                "reference": reference,
                "probability_change": float(probability - alternative),
            }
        )
    return sorted(drivers, key=lambda d: abs(d["probability_change"]), reverse=True)


def predict(feature_rows: list[dict], explain: bool = False) -> list[dict]:
    """Score one or more readings (internal column names) and build rich results."""
    bundle = load_bundle()
    raw = validate_features(pd.DataFrame(feature_rows))
    features = add_engineered_features(raw)

    probabilities = bundle["model"].predict_proba(features)[:, 1]
    mode_probabilities = {code: model.predict_proba(features)[:, 1] for code, model in bundle["mode_models"].items()}
    threshold = float(bundle["threshold"])

    results = []
    for i, probability in enumerate(np.asarray(probabilities, dtype=float)):
        level, advice = classify_risk(probability, threshold)
        modes = sorted(
            (
                {
                    "code": code.upper(),
                    "name": FAILURE_MODES[code],
                    "probability": float(values[i]),
                    "reliable": bool(bundle["mode_reliability"].get(code, False)),
                }
                for code, values in mode_probabilities.items()
            ),
            key=lambda m: m["probability"],
            reverse=True,
        )
        result = {
            "probability": float(probability),
            "alert": bool(probability >= threshold),
            "threshold": threshold,
            "risk_level": level,
            "recommendation": advice,
            "failure_modes": modes,
            "out_of_range": _out_of_range(raw.iloc[i], bundle["reference"]),
        }
        if explain:
            result["drivers"] = _drivers(raw.iloc[[i]], float(probability), bundle)
        results.append(result)

    return results


def drift_report(history: list[dict], minimum_samples: int = 30) -> dict:
    """
    Compare recent inputs with the training distribution.

    Standardised mean shift = |recent mean - training mean| / training std.
    A shift above 1 means recent traffic looks noticeably different from what
    the model learned on. This is a heuristic early warning - real performance
    monitoring needs the true outcomes, which arrive later.
    """
    bundle = load_bundle()
    if len(history) < minimum_samples:
        return {
            "sample_count": len(history),
            "minimum_samples": minimum_samples,
            "status": "insufficient samples",
            "features": [],
        }

    recent = pd.DataFrame(
        [
            {
                "air_temp_k": h["air"],
                "process_temp_k": h["process"],
                "rotational_speed_rpm": h["rpm"],
                "torque_nm": h["torque"],
                "tool_wear_min": h["wear"],
            }
            for h in history
        ]
    )

    features = []
    for column in NUMERIC_FEATURES:
        ref = bundle["reference"][column]
        shift = abs(float(recent[column].mean()) - ref["mean"]) / max(ref["std"], 1e-9)
        outside = float(((recent[column] < ref["p01"]) | (recent[column] > ref["p99"])).mean())
        features.append(
            {
                "feature": column,
                "label": FEATURE_LABELS[column],
                "training_mean": ref["mean"],
                "recent_mean": float(recent[column].mean()),
                "standardized_mean_shift": shift,
                "share_out_of_range": outside,
                "flag": bool(shift > 1 or outside > 0.1),
            }
        )

    flagged = sum(f["flag"] for f in features)
    return {
        "sample_count": len(history),
        "minimum_samples": minimum_samples,
        "status": "drift suspected" if flagged else "stable",
        "flagged_features": flagged,
        "alert_rate": float(np.mean([h["alert"] for h in history])),
        "features": features,
    }
