"""Restrictions and road indexes, and the final score preview of grid cells."""

import geopandas as gpd
import numpy as np
import pandas as pd

from app.config import CRS_METRIC
from app.services.pipeline.geometry import cover_pct_by_sindex
from app.services.pipeline.readers import empty_layer
from app.services.scoring import (
    DEFAULT_RESTRICTIONS_WEIGHT,
    DEFAULT_ROAD_WEIGHT,
    DEFAULT_SOIL_WEIGHT,
    final_score,
    normalize_weights,
)

# Distance at which the raw road score drops to one half.
ROAD_HALF_SCORE_DISTANCE_M = 1500.0

# Roads further than this do not change the score (the transformed value is below 1e-8), so it is
# enough to look for the nearest road within this distance around a tile.
ROAD_SEARCH_DISTANCE_M = 15_000

# An index x becomes x ** ((1 - x) * sharpness): high values are kept, low values are suppressed.
SOIL_SHARPNESS = 5
ROAD_SHARPNESS = 10
RESTRICTIONS_SHARPNESS = 10

# Suitability of forest groups I-IV for forestry.
FOREST_GROUP_SCORES = {1: 0.1, 2: 0.4, 3: 0.7, 4: 1.0}

VMT_FOREST_WEIGHT = 0.4
VMT_NON_STATE_WEIGHT = 0.2
VMT_GROUPS_WEIGHT = 0.4


def sharpen(index, sharpness: float):
    return np.power(index, (1 - index) * sharpness)


def combine_natura_layers(*layers: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    non_empty_layers = [layer for layer in layers if not layer.empty]
    if not non_empty_layers:
        return empty_layer()

    natura = gpd.GeoDataFrame(pd.concat(non_empty_layers, ignore_index=True), crs=CRS_METRIC)
    return natura.dissolve().reset_index(drop=True)


def apply_forest_group_coverages(
    grid: gpd.GeoDataFrame, forest: gpd.GeoDataFrame
) -> gpd.GeoDataFrame:
    for group in FOREST_GROUP_SCORES:
        subset = forest[forest["grupe"] == group] if "grupe" in forest.columns else empty_layer()
        grid = cover_pct_by_sindex(grid, subset, f"grp{group}_pct")

    return grid


def calculate_vmt_index(grid: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    grid = grid.copy()
    forest_pct = grid["forest_pct"].fillna(0.0)
    valstybinis_pct = grid["valstybinis_pct"].fillna(0.0)
    groups_score = sum(
        score * grid[f"grp{group}_pct"].fillna(0.0) for group, score in FOREST_GROUP_SCORES.items()
    )

    vmt_index = np.zeros(len(grid))
    nonzero = forest_pct > 1e-9
    vmt_index[nonzero] = (
        VMT_FOREST_WEIGHT * forest_pct[nonzero]
        + VMT_NON_STATE_WEIGHT
        * (1.0 - (valstybinis_pct[nonzero] / forest_pct[nonzero]).clip(0.0, 1.0))
        + VMT_GROUPS_WEIGHT * (groups_score[nonzero] / forest_pct[nonzero]).clip(0.0, 1.0)
    )
    grid["vmt_index"] = np.clip(vmt_index, 0.0, 1.0)
    return grid


def calculate_restrictions_index(grid: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    grid = grid.copy()
    raw_index = ((grid["n2000_index"] + grid["vmt_index"]) / 2.0).clip(0.0, 1.0)
    grid["restrictions_index"] = sharpen(raw_index, RESTRICTIONS_SHARPNESS)
    return grid


def calculate_road_score(grid: gpd.GeoDataFrame, roads: gpd.GeoDataFrame | None) -> pd.Series:
    scores = pd.Series(np.zeros(len(grid)), index=grid.index)

    if roads is None or roads.empty or grid.empty:
        return scores

    has_geometry = (grid.geometry.notna() & ~grid.geometry.is_empty).to_numpy()
    _, distances = roads.sindex.nearest(
        grid.geometry[has_geometry], return_all=False, return_distance=True
    )
    scores[has_geometry] = 1.0 / (1.0 + distances / ROAD_HALF_SCORE_DISTANCE_M)
    return scores


def apply_score_transforms(grid: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    grid = grid.copy()
    grid["soil_index"] = sharpen(grid["soil_index"], SOIL_SHARPNESS)
    grid["road_score"] = sharpen(grid["road_score"], ROAD_SHARPNESS)
    return grid


def calculate_preview_final_score(grid: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    grid = grid.copy()
    weights = normalize_weights(
        DEFAULT_RESTRICTIONS_WEIGHT, DEFAULT_SOIL_WEIGHT, DEFAULT_ROAD_WEIGHT
    )
    grid["final_score"] = final_score(
        grid["restrictions_index"].fillna(0.0),
        grid["soil_index"].fillna(0.0),
        grid["road_score"].fillna(0.0),
        weights,
    ).clip(0.0, 1.0)
    return grid
