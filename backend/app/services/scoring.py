"""Investment score definition shared by the GIS pipeline (NumPy) and the map queries (SQL)."""

import numpy as np

# Default user weights, in percent.
DEFAULT_RESTRICTIONS_WEIGHT = 40
DEFAULT_SOIL_WEIGHT = 30
DEFAULT_ROAD_WEIGHT = 30

# Exponents reduce the contribution of mediocre index values.
RESTRICTIONS_EXPONENT = 1.8
SOIL_EXPONENT = 1.25
ROAD_EXPONENT = 1.15

# Heavily restricted cells lose a part of the final score.
RESTRICTIONS_PENALTY_THRESHOLD = 0.35
RESTRICTIONS_PENALTY_FACTOR = 0.5

GREEN_THRESHOLD = 0.66
YELLOW_THRESHOLD = 0.33

# SQL equivalent of final_score(); expects :w_restr, :w_soil and :w_road that add up to 1.
FINAL_SCORE_SQL = f"""
    (
        (
            POWER(COALESCE(restrictions_index, 0), {RESTRICTIONS_EXPONENT}) * :w_restr +
            POWER(COALESCE(soil_index, 0), {SOIL_EXPONENT}) * :w_soil +
            POWER(COALESCE(road_score, 0), {ROAD_EXPONENT}) * :w_road
        )
        *
        CASE
            WHEN COALESCE(restrictions_index, 0) < {RESTRICTIONS_PENALTY_THRESHOLD}
            THEN {RESTRICTIONS_PENALTY_FACTOR}
            ELSE 1.0
        END
    )
"""


def normalize_weights(w_restr: float, w_soil: float, w_road: float) -> tuple[float, float, float]:
    total = w_restr + w_soil + w_road
    if total <= 0:
        raise ValueError("Bent vienas svoris turi būti didesnis už 0")
    return (
        w_restr / total,
        w_soil / total,
        w_road / total,
    )


def final_score(restrictions_index, soil_index, road_score, weights: tuple[float, float, float]):
    w_restr, w_soil, w_road = weights
    penalty = np.where(
        restrictions_index < RESTRICTIONS_PENALTY_THRESHOLD,
        RESTRICTIONS_PENALTY_FACTOR,
        1.0,
    )
    return (
        np.power(restrictions_index, RESTRICTIONS_EXPONENT) * w_restr
        + np.power(soil_index, SOIL_EXPONENT) * w_soil
        + np.power(road_score, ROAD_EXPONENT) * w_road
    ) * penalty


def classify(score: float) -> str:
    if score >= GREEN_THRESHOLD:
        return "GREEN"
    if score >= YELLOW_THRESHOLD:
        return "YELLOW"
    return "RED"
