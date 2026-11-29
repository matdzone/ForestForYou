"""Descriptive cell attributes: municipality, county and forest type."""

import geopandas as gpd

from app.services.admin_areas import county_for_municipality, normalize_municipality_name
from app.services.pipeline.geometry import dominant_value_by_overlap

MUNICIPALITY_COLUMN = "Savivaldybe"
CLC_CODE_COLUMNS = ("Code_18", "code_18", "CODE_18")
FOREST_TYPE_BY_CLC_CODE = {
    "311": "Lapuočių miškai",
    "312": "Spygliuočių miškai",
    "313": "Mišrūs miškai",
}


def assign_admin_areas(
    grid: gpd.GeoDataFrame, admin_layer: gpd.GeoDataFrame | None
) -> gpd.GeoDataFrame:
    grid = grid.copy()
    grid["municipality"] = None
    grid["county"] = None

    if (
        admin_layer is None
        or admin_layer.empty
        or grid.empty
        or MUNICIPALITY_COLUMN not in admin_layer.columns
    ):
        return grid

    municipalities = [
        normalize_municipality_name(name)
        for name in dominant_value_by_overlap(grid, admin_layer, MUNICIPALITY_COLUMN)
    ]
    grid["municipality"] = municipalities
    grid["county"] = [county_for_municipality(name) for name in municipalities]
    return grid


def assign_dominant_forest_type(
    grid: gpd.GeoDataFrame, clc: gpd.GeoDataFrame | None
) -> gpd.GeoDataFrame:
    grid = grid.copy()
    grid["forest_type"] = None

    if clc is None or clc.empty or grid.empty:
        return grid

    code_column = next((name for name in CLC_CODE_COLUMNS if name in clc.columns), None)
    if code_column is None:
        return grid

    forest = clc.copy()
    forest["forest_type"] = forest[code_column].astype(str).str.strip().map(FOREST_TYPE_BY_CLC_CODE)
    forest = forest[forest["forest_type"].notna()]
    if forest.empty:
        return grid

    grid["forest_type"] = dominant_value_by_overlap(grid, forest, "forest_type")
    return grid
