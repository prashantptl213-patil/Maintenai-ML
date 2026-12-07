"""
Request and response models.

The public API uses short field names (`air`, `rpm`, ...) because they are
pleasant to type in a CSV or curl command. `Reading.to_feature_row` maps them
to the internal column names used during training.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Reading(BaseModel):
    """One snapshot of a machine's operating conditions."""

    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False,
        json_schema_extra={
            "example": {"type": "L", "air": 300.0, "process": 310.0, "rpm": 1500, "torque": 40.0, "wear": 120}
        },
    )

    type: Literal["L", "M", "H"] = Field(description="Product quality variant")
    air: float = Field(gt=0, le=1000, description="Air temperature in Kelvin")
    process: float = Field(gt=0, le=1000, description="Process temperature in Kelvin")
    rpm: float = Field(ge=0, le=100_000, description="Rotational speed in rpm")
    torque: float = Field(ge=0, le=10_000, description="Torque in Nm")
    wear: float = Field(ge=0, le=100_000, description="Tool wear in minutes")

    def to_feature_row(self) -> dict:
        return {
            "type": self.type,
            "air_temp_k": self.air,
            "process_temp_k": self.process,
            "rotational_speed_rpm": self.rpm,
            "torque_nm": self.torque,
            "tool_wear_min": self.wear,
        }


class BatchRequest(BaseModel):
    readings: list[Reading] = Field(min_length=1, max_length=1000)


class Driver(BaseModel):
    feature: str
    label: str
    value: float | str
    reference: float | str
    probability_change: float


class FailureMode(BaseModel):
    code: str
    name: str
    probability: float
    reliable: bool


class Prediction(BaseModel):
    probability: float = Field(description="Calibrated probability of failure")
    alert: bool
    threshold: float
    risk_level: Literal["low", "elevated", "high", "critical"]
    recommendation: str
    failure_modes: list[FailureMode]
    out_of_range: list[str] = Field(description="Inputs outside the 1st-99th percentile seen in training")
    drivers: list[Driver] | None = None
