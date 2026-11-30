"""Soil texture, profile and combined soil index."""

import geopandas as gpd
import numpy as np
import pandas as pd

from app.services.pipeline.geometry import drop_empty_geoms, weighted_mean_by_overlap

TEXTURE_COLUMNS = ("TEX_K_P", "TEX_K_D", "TEX_F_P", "TEX_F_D")
TEXTURE_SCORES = {
    "z": 5.0,
    "s": 10.0,
    "s1": 20.0,
    "ps": 30.0,
    "sp": 40.0,
    "sp2": 50.0,
    "p": 55.0,
    "p1": 60.0,
    "p2": 70.0,
    "dps": 80.0,
    "da": 85.0,
    "dp": 90.0,
    "dp1": 92.0,
    "dp2": 94.0,
    "sm": 95.0,
    "dm": 97.0,
    "m": 100.0,
}

PROFILE_COLUMNS = ("DRA", "PH_L", "TOP", "LAEL", "SLGR", "ABST", "SIST")
DRAINAGE_SCORES = {
    "0": 100.0,
    "1": 100.0,
    "2": 75.0,
    "3": 50.0,
    "4": 25.0,
    "5": 0.0,
    "E": 100.0,
    "S": 100.0,
    "W": 100.0,
    "M": 75.0,
    "I": 50.0,
    "P": 25.0,
    "V": 0.0,
}
TOPOGRAPHY_SCORES = {
    "F": 100.0,
    "A": 100.0,
    "G": 100.0,
    "U": 75.0,
    "R": 50.0,
    "H": 50.0,
    "S": 25.0,
}
LAND_ELEMENT_SCORES = {
    "PL": 100.0,
    "WW": 100.0,
    "IF": 100.0,
    "TE": 100.0,
    "HI": 75.0,
    "DU": 75.0,
    "SL": 50.0,
    "OR": 50.0,
    "RV": 50.0,
    "DE": 25.0,
    "VA": 25.0,
    "ID": 25.0,
}
STONE_ABUNDANCE_SCORES = {
    "N": 100.0,
    "V": 100.0,
    "F": 75.0,
    "C": 50.0,
    "M": 25.0,
}
STONE_SIZE_SCORES = {
    "C": 100.0,
    "S": 100.0,
    "B": 50.0,
    "L": 25.0,
}

PROFILE_SCORE_COLUMNS = ["dra_score", "ph_score", "reljef_score", "akmen_score"]

# The drainage score is stored with the cell, but it is not a part of the soil index.
SOIL_INDEX_WEIGHTS = {
    "tex_score": 0.40,
    "ph_score": 0.20,
    "reljef_score": 0.20,
    "akmen_score": 0.20,
}


def ensure_columns(gdf: gpd.GeoDataFrame, columns) -> gpd.GeoDataFrame:
    for column in columns:
        if column not in gdf.columns:
            gdf[column] = None
    return gdf


def score_by_code(series: pd.Series, scores: dict[str, float], uppercase: bool) -> pd.Series:
    def score(value) -> float:
        if value is None:
            return 0.0
        code = str(value).strip()
        return scores.get(code.upper() if uppercase else code.lower(), 0.0)

    return series.apply(score)


def ph_score(value) -> float:
    try:
        ph = float(value)
    except (TypeError, ValueError):
        return 0.0
    if 5.5 <= ph <= 7.0:
        return 100.0
    if 5.0 <= ph < 5.5 or 7.0 < ph <= 7.5:
        return 75.0
    if 4.5 <= ph < 5.0 or 7.5 < ph <= 8.0:
        return 50.0
    return 25.0


def slope_score(value) -> float:
    try:
        gradient = int(float(value))
    except (TypeError, ValueError, OverflowError):
        return 0.0
    if 1 <= gradient <= 3:
        return 100.0
    if gradient == 4:
        return 75.0
    if gradient == 5:
        return 50.0
    if 6 <= gradient <= 7:
        return 25.0
    return 0.0


def compute_soil_texture_scores(soil_gdf: gpd.GeoDataFrame | None) -> gpd.GeoDataFrame | None:
    if soil_gdf is None or soil_gdf.empty:
        return soil_gdf

    soil_gdf = ensure_columns(soil_gdf.copy(), TEXTURE_COLUMNS)

    score_columns = [f"{column.lower()}_score" for column in TEXTURE_COLUMNS]
    for column, score_column in zip(TEXTURE_COLUMNS, score_columns, strict=True):
        soil_gdf[score_column] = score_by_code(soil_gdf[column], TEXTURE_SCORES, uppercase=False)

    soil_gdf["tex_score"] = soil_gdf[score_columns].mean(axis=1).fillna(0.0).clip(0.0, 100.0)
    return soil_gdf


def compute_profile_scores(profile_gdf: gpd.GeoDataFrame | None) -> gpd.GeoDataFrame | None:
    if profile_gdf is None or profile_gdf.empty:
        return profile_gdf

    profile_gdf = ensure_columns(profile_gdf.copy(), PROFILE_COLUMNS)

    for score_column, source_column, scores in (
        ("dra_score", "DRA", DRAINAGE_SCORES),
        ("top_score", "TOP", TOPOGRAPHY_SCORES),
        ("lael_score", "LAEL", LAND_ELEMENT_SCORES),
        ("abst_score", "ABST", STONE_ABUNDANCE_SCORES),
        ("sist_score", "SIST", STONE_SIZE_SCORES),
    ):
        profile_gdf[score_column] = score_by_code(
            profile_gdf[source_column], scores, uppercase=True
        )

    profile_gdf["ph_score"] = profile_gdf["PH_L"].apply(ph_score)
    profile_gdf["slgr_score"] = profile_gdf["SLGR"].apply(slope_score)
    profile_gdf["reljef_score"] = (
        profile_gdf[["top_score", "lael_score", "slgr_score"]].mean(axis=1).fillna(0.0)
    )
    profile_gdf["akmen_score"] = profile_gdf[["abst_score", "sist_score"]].mean(axis=1).fillna(0.0)

    return profile_gdf


def soil_weighted_texture(
    grid: gpd.GeoDataFrame, soil: gpd.GeoDataFrame | None
) -> gpd.GeoDataFrame:
    grid = grid.copy()
    grid["tex_score"] = 0.0

    if soil is None or soil.empty or grid.empty:
        return grid

    grid["tex_score"] = weighted_mean_by_overlap(grid, soil, "tex_score")
    return grid


def aggregate_profile_scores(
    grid: gpd.GeoDataFrame, profile_points: gpd.GeoDataFrame | None
) -> gpd.GeoDataFrame:
    grid = grid.copy()
    grid[PROFILE_SCORE_COLUMNS] = 0.0

    if profile_points is None or profile_points.empty or grid.empty:
        return grid

    points = drop_empty_geoms(profile_points).sjoin(
        grid[["cell_local_id", "geometry"]], predicate="within", how="inner"
    )
    if points.empty:
        return grid

    means = points.groupby("cell_local_id")[PROFILE_SCORE_COLUMNS].mean()
    for column in PROFILE_SCORE_COLUMNS:
        grid[column] = grid["cell_local_id"].map(means[column]).fillna(0.0)

    return grid


def build_soil_index(grid: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    grid = grid.copy()

    for column in ["tex_score", *PROFILE_SCORE_COLUMNS]:
        if column not in grid.columns:
            grid[column] = 0.0

    soil_score_100 = np.round(
        sum(grid[column].fillna(0.0) * weight for column, weight in SOIL_INDEX_WEIGHTS.items()),
        0,
    )

    grid["soil_index_raw"] = soil_score_100.clip(0.0, 100.0)
    grid["soil_index"] = (grid["soil_index_raw"] / 100.0).clip(0.0, 1.0)
    return grid
