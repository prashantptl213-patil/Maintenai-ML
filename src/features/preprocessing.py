"""
Preprocessing - encoding and scaling.

Wrapped in a scikit-learn ColumnTransformer and placed *inside* every model
pipeline, so the encoder and scaler are re-fitted on each cross-validation
fold's training part. This is what keeps statistics from the validation and
test rows from leaking into training.
"""

from __future__ import annotations

from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.config import CATEGORICAL_FEATURES


def build_preprocessor(feature_columns: list[str]) -> ColumnTransformer:
    """One-hot encode product type and standardise every numeric column."""
    numeric = [c for c in feature_columns if c not in CATEGORICAL_FEATURES]
    return ColumnTransformer(
        transformers=[
            (
                "categorical",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                CATEGORICAL_FEATURES,
            ),
            ("numeric", StandardScaler(), numeric),
        ],
        verbose_feature_names_out=False,
    )
