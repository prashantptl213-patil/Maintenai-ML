"""
Step 4 - Feature engineering.

WHY
    EDA showed that single sensors relate to failure in a U-shaped, non-linear
    way, and that the physics lives in *combinations* of sensors. Encoding
    those combinations explicitly lets even a simple model see the pattern and
    makes the learned behaviour easier to explain.

HOW - three physically motivated features
    temp_gap_k      process temperature - air temperature
                    Heat can only leave the machine if the process runs hotter
                    than the room. A small gap means poor heat dissipation (HDF).

    power_w         torque x angular velocity = torque x rpm x 2*pi / 60
                    Mechanical power. Both too little and too much power stress
                    the drive train (PWF).

    strain_nm_min   torque x tool wear
                    A worn tool under high torque is the textbook overstrain
                    scenario (OSF).

All three are pure functions of a single row, so they cannot leak information
between train and test and behave identically at inference time.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.feature_selection import mutual_info_classif

from src.config import ENGINEERED_FEATURES, FEATURE_LABELS, NUMERIC_FEATURES, RAW_FEATURES, TARGET

FEATURE_RATIONALE = {
    "temp_gap_k": {
        "formula": "process_temp_k - air_temp_k",
        "mechanism": "Heat dissipation failure (HDF)",
        "why": "A small gap between machine and ambient temperature means heat cannot escape.",
    },
    "power_w": {
        "formula": "torque_nm x rotational_speed_rpm x 2pi / 60",
        "mechanism": "Power failure (PWF)",
        "why": "Mechanical power outside a safe band overloads or under-drives the spindle.",
    },
    "strain_nm_min": {
        "formula": "torque_nm x tool_wear_min",
        "mechanism": "Overstrain failure (OSF)",
        "why": "A worn tool under high torque is the classic overstrain condition.",
    },
}


def add_engineered_features(x: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of the raw features with the three engineered columns appended."""
    out = x[RAW_FEATURES].copy()
    out["temp_gap_k"] = out["process_temp_k"] - out["air_temp_k"]
    out["power_w"] = out["torque_nm"] * out["rotational_speed_rpm"] * 2 * np.pi / 60
    out["strain_nm_min"] = out["torque_nm"] * out["tool_wear_min"]
    return out


def feature_report(df: pd.DataFrame, random_state: int = 42) -> dict:
    """
    Quantify how much each engineered feature adds.

    Mutual information measures *any* dependency (linear or not) between a
    feature and the target, which suits the U-shaped relationships we saw.
    """
    x = add_engineered_features(df)
    numeric = NUMERIC_FEATURES + ENGINEERED_FEATURES

    mi = mutual_info_classif(x[numeric], df[TARGET], random_state=random_state)
    linear = [abs(float(np.corrcoef(x[c], df[TARGET])[0, 1])) for c in numeric]

    scores = sorted(
        (
            {
                "feature": column,
                "label": FEATURE_LABELS[column],
                "kind": "engineered" if column in ENGINEERED_FEATURES else "raw",
                "mutual_information": float(mi[i]),
                "abs_correlation": linear[i],
            }
            for i, column in enumerate(numeric)
        ),
        key=lambda s: s["mutual_information"],
        reverse=True,
    )

    top = scores[0]
    engineered_in_top3 = sum(s["kind"] == "engineered" for s in scores[:3])

    return {
        "step": 4,
        "title": "Feature engineering",
        "why": (
            "EDA showed risk depends on sensor *combinations* and is non-linear. Encoding the "
            "underlying physics as features hands that knowledge to every model and keeps "
            "the explanations meaningful to a maintenance engineer."
        ),
        "how": [
            "Derive temperature gap, mechanical power and strain from the raw sensors.",
            "One-hot encode product type (no false ordering between L, M and H).",
            "Standardise numeric columns - required by Logistic Regression and SVM, harmless "
            "for trees. Scalers are fitted on the training split only.",
            "Score every feature with mutual information against the target.",
        ],
        "engineered": [{"feature": k, "label": FEATURE_LABELS[k], **v} for k, v in FEATURE_RATIONALE.items()],
        "feature_scores": scores,
        "final_feature_set": RAW_FEATURES + ENGINEERED_FEATURES,
        "excluded": {
            "UDI, Product ID": "identifiers",
            "TWF, HDF, PWF, OSF, RNF": "target leakage - known only after failure",
        },
        "findings": [
            f"Most informative feature: {top['label']} (MI {top['mutual_information']:.4f}, "
            f"{top['kind']}).",
            f"{engineered_in_top3} of the top 3 features by mutual information "
            f"{'is' if engineered_in_top3 == 1 else 'are'} engineered.",
            "Note the gap between mutual information and linear correlation for power: its "
            "relationship with failure is two-sided (too low AND too high), which a correlation "
            "coefficient cannot see.",
            "The ablation study in step 5 measures the actual model gain from these features.",
        ],
    }
