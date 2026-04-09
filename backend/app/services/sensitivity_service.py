from dataclasses import dataclass
from typing import Literal

SensitivityLevel = Literal["low", "medium", "high"]


@dataclass
class SensitivityThresholds:
    global_threshold: float
    high_risk_min: float
    medium_risk_min: float


_current_level: SensitivityLevel = "medium"


def get_sensitivity_level() -> SensitivityLevel:
    return _current_level


def set_sensitivity_level(level: SensitivityLevel) -> SensitivityLevel:
    global _current_level
    _current_level = level
    return _current_level


def get_thresholds(default_threshold: float) -> SensitivityThresholds:
    level = get_sensitivity_level()
    if level == "low":
        return SensitivityThresholds(
            global_threshold=max(default_threshold, 0.90),
            high_risk_min=0.70,
            medium_risk_min=0.75,
        )
    if level == "high":
        return SensitivityThresholds(
            global_threshold=min(default_threshold, 0.75),
            high_risk_min=0.45,
            medium_risk_min=0.50,
        )
    return SensitivityThresholds(
        global_threshold=default_threshold,
        high_risk_min=0.55,
        medium_risk_min=0.60,
    )
