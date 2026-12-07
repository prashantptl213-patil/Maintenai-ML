"""Step 4: feature engineering."""

import pandas as pd
import pytest

from src.config import ENGINEERED_FEATURES, RAW_FEATURES
from src.data.cleaning import clean_data
from src.features.engineering import add_engineered_features, feature_report


def _reading(**overrides) -> pd.DataFrame:
    row = {"type": "L", "air_temp_k": 300.0, "process_temp_k": 310.0,
           "rotational_speed_rpm": 1500.0, "torque_nm": 40.0, "tool_wear_min": 120.0}
    return pd.DataFrame([{**row, **overrides}])


def test_engineered_values_match_physics():
    x = add_engineered_features(_reading())
    assert x["temp_gap_k"].iloc[0] == pytest.approx(10.0)
    assert x["power_w"].iloc[0] == pytest.approx(6283.1853, rel=1e-6)  # 40 Nm at 1500 rpm
    assert x["strain_nm_min"].iloc[0] == pytest.approx(4800.0)


def test_engineering_keeps_raw_columns_and_order():
    x = add_engineered_features(_reading())
    assert list(x.columns) == RAW_FEATURES + ENGINEERED_FEATURES


def test_feature_report_scores_every_numeric_feature(raw_frame):
    clean, _ = clean_data(raw_frame)
    report = feature_report(clean)
    scored = {s["feature"] for s in report["feature_scores"]}
    assert set(ENGINEERED_FEATURES) <= scored
    assert all(s["mutual_information"] >= 0 for s in report["feature_scores"])
