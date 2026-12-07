"""Steps 1-3: ingestion, cleaning and EDA."""

import numpy as np
import pandas as pd
import pytest

from src.config import TARGET
from src.data.cleaning import clean_data, validate_features
from src.data.eda import explore
from src.data.ingestion import describe_raw_data, load_raw_data


def test_load_rejects_missing_columns(tmp_path, raw_frame):
    path = tmp_path / "broken.csv"
    raw_frame.drop(columns=["Torque [Nm]"]).to_csv(path, index=False)
    with pytest.raises(ValueError, match="Torque"):
        load_raw_data(path)


def test_load_handles_byte_order_mark(tmp_path, raw_frame):
    path = tmp_path / "bom.csv"
    raw_frame.to_csv(path, index=False, encoding="utf-8-sig")
    assert load_raw_data(path).columns[0] == "UDI"


def test_describe_marks_failure_modes_as_leakage(tmp_path, raw_frame):
    path = tmp_path / "data.csv"
    raw_frame.to_csv(path, index=False)
    roles = {d["column"]: d["role"] for d in describe_raw_data(raw_frame, path)["data_dictionary"]}
    assert roles["OSF"] == "leakage"
    assert roles["UDI"] == "identifier"
    assert roles["Machine failure"] == "target"


def test_cleaning_drops_ids_duplicates_and_impossible_rows(raw_frame):
    dirty = pd.concat([raw_frame, raw_frame.iloc[:5]], ignore_index=True)  # 5 duplicates
    dirty.loc[0, "Air temperature [K]"] = -5  # impossible Kelvin
    dirty.loc[1, "Type"] = "Z"  # unknown product type
    dirty.loc[2, "Torque [Nm]"] = np.nan  # gap to impute

    clean, report = clean_data(dirty)

    assert "UDI" not in clean.columns and "Product ID" not in clean.columns
    assert not clean.duplicated().any()
    assert clean["torque_nm"].notna().all()
    assert set(clean["type"]) <= {"L", "M", "H"}
    assert report["rows_out"] == len(clean)
    assert report["rows_removed"] >= 2


def test_cleaning_keeps_outliers(raw_frame):
    clean, report = clean_data(raw_frame)
    assert len(clean) == len(raw_frame)
    assert any(o["outliers"] > 0 for o in report["outliers"])


def test_validate_features_rejects_bad_input():
    good = pd.DataFrame([{"type": "L", "air_temp_k": 300, "process_temp_k": 310,
                          "rotational_speed_rpm": 1500, "torque_nm": 40, "tool_wear_min": 10}])
    assert len(validate_features(good)) == 1

    with pytest.raises(ValueError, match="type"):
        validate_features(good.assign(type="X"))
    with pytest.raises(ValueError, match="negative"):
        validate_features(good.assign(torque_nm=-1))
    with pytest.raises(ValueError, match="Kelvin"):
        validate_features(good.assign(air_temp_k=0))


def test_eda_reports_imbalance_and_correlation(raw_frame):
    clean, _ = clean_data(raw_frame)
    report = explore(clean)
    balance = report["class_balance"]
    assert balance["failure"] == clean[TARGET].sum()
    assert 0 < balance["failure_rate"] < 1
    assert len(report["correlation"]["matrix"]) == 6
    assert report["findings"]
