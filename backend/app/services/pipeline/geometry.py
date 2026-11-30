"""Geometry preparation, grid and tile building, and cell/feature overlaps."""

import math

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from shapely.geometry import box

from app.config import CRS_METRIC

Bounds = tuple[float, float, float, float]


def simplify_geoms(gdf: gpd.GeoDataFrame, tol: float) -> gpd.GeoDataFrame:
    if gdf.empty or tol <= 0:
        return gdf
    gdf = gdf.copy()
    gdf["geometry"] = gdf.geometry.simplify(tol, preserve_topology=True)
    return gdf


def drop_empty_geoms(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    return gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty].copy()


def fix_invalid(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    if gdf.empty:
        return gdf
    gdf = gdf.copy()
    invalid = ~gdf.geometry.is_valid
    if invalid.any():
        gdf.loc[invalid, "geometry"] = gdf.loc[invalid].buffer(0)
    return drop_empty_geoms(gdf)


def prepare_layer(gdf: gpd.GeoDataFrame, simplify_tol_m: float) -> gpd.GeoDataFrame:
    return fix_invalid(simplify_geoms(gdf, simplify_tol_m))


def prepare_layers(
    layer_map: dict[str, gpd.GeoDataFrame], simplify_tol_m: float
) -> dict[str, gpd.GeoDataFrame]:
    return {name: prepare_layer(gdf, simplify_tol_m) for name, gdf in layer_map.items()}


def filter_by_bounds(gdf: gpd.GeoDataFrame, bounds: Bounds | None) -> gpd.GeoDataFrame:
    if bounds is None:
        return gdf

    return gdf[gdf.intersects(box(*bounds))].copy()


def expand_bounds(bounds: Bounds, distance: float) -> Bounds:
    minx, miny, maxx, maxy = bounds
    return minx - distance, miny - distance, maxx + distance, maxy + distance


def align_tile_size(grid_size: int, tile_size: int) -> int:
    """Round the tile size up to a whole number of cells so that tiles do not overlap."""
    return math.ceil(tile_size / grid_size) * grid_size


def build_square_geoms(bounds: Bounds, size: int) -> np.ndarray:
    """Squares that cover the bounds, ordered by x and then by y."""
    minx, miny, maxx, maxy = bounds
    xs = np.arange(minx, maxx, size)
    ys = np.arange(miny, maxy, size)
    x, y = np.meshgrid(xs, ys, indexing="ij")
    return shapely.box(x.ravel(), y.ravel(), x.ravel() + size, y.ravel() + size)


def build_grid_for_bounds(bounds: Bounds, size: int) -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(geometry=build_square_geoms(bounds, size), crs=CRS_METRIC)


def build_tiles(
    gdf: gpd.GeoDataFrame, tile_size: int, limit_bounds: Bounds | None = None
) -> list[Bounds]:
    """Tiles that intersect the features and, when given, the limiting bounds."""
    minx, miny, maxx, maxy = gdf.total_bounds
    bounds = (
        math.floor(minx / tile_size) * tile_size,
        math.floor(miny / tile_size) * tile_size,
        math.ceil(maxx / tile_size) * tile_size,
        math.ceil(maxy / tile_size) * tile_size,
    )

    geoms = build_square_geoms(bounds, tile_size)
    if limit_bounds is not None:
        geoms = geoms[shapely.intersects(geoms, box(*limit_bounds))]

    tile_positions, _ = gdf.sindex.query(geoms, predicate="intersects")
    return [tuple(geom.bounds) for geom in geoms[np.unique(tile_positions)]]


def cell_overlaps(grid: gpd.GeoDataFrame, layer: gpd.GeoDataFrame) -> pd.DataFrame:
    """Area shared by every intersecting pair of a grid cell and a layer feature (by position)."""
    cells = grid.geometry.to_numpy()
    features = layer.geometry.to_numpy()
    cell_positions, feature_positions = layer.sindex.query(cells, predicate="intersects")

    # A cell that lies inside a feature shares all its area with it. Checking this with the
    # (prepared) feature is much faster than intersecting the cell with a detailed outline.
    inner_features, inner_cells = grid.sindex.query(features, predicate="contains_properly")
    inside = np.isin(
        cell_positions * len(features) + feature_positions,
        inner_cells * len(features) + inner_features,
    )

    areas = shapely.area(cells[cell_positions])
    areas[~inside] = shapely.area(
        shapely.intersection(cells[cell_positions[~inside]], features[feature_positions[~inside]])
    )

    return pd.DataFrame({"cell": cell_positions, "feature": feature_positions, "area": areas})


def sum_by_cell(overlaps: pd.DataFrame, values: pd.Series, cell_count: int) -> np.ndarray:
    return np.bincount(overlaps["cell"], weights=values, minlength=cell_count)


def cover_pct_by_sindex(
    grid: gpd.GeoDataFrame, layer: gpd.GeoDataFrame | None, col_name: str
) -> gpd.GeoDataFrame:
    """Share of every cell that is covered by the layer."""
    grid = grid.copy()
    grid[col_name] = 0.0

    if layer is None or layer.empty or grid.empty:
        return grid

    overlaps = cell_overlaps(grid, drop_empty_geoms(layer))
    covered_area = sum_by_cell(overlaps, overlaps["area"], len(grid))
    cell_area = grid.geometry.area.to_numpy()

    grid[col_name] = np.clip(covered_area / np.where(cell_area > 0, cell_area, 1.0), 0.0, 1.0)
    return grid


def weighted_mean_by_overlap(
    grid: gpd.GeoDataFrame, layer: gpd.GeoDataFrame, value_col: str
) -> np.ndarray:
    """Mean of a layer attribute in every cell, weighted by the shared area."""
    layer = drop_empty_geoms(layer)
    overlaps = cell_overlaps(grid, layer)
    values = layer[value_col].to_numpy()[overlaps["feature"]]

    total_area = sum_by_cell(overlaps, overlaps["area"], len(grid))
    weighted_sum = sum_by_cell(overlaps, overlaps["area"] * values, len(grid))

    return np.divide(
        weighted_sum, total_area, out=np.zeros(len(grid), dtype=float), where=total_area > 0
    )


def dominant_value_by_overlap(
    grid: gpd.GeoDataFrame, layer: gpd.GeoDataFrame, value_col: str
) -> list:
    """Layer attribute that shares the largest area with every cell, None when nothing overlaps."""
    layer = drop_empty_geoms(layer)
    overlaps = cell_overlaps(grid, layer)
    overlaps["value"] = layer[value_col].to_numpy()[overlaps["feature"]]
    overlaps = overlaps[overlaps["area"] > 0]

    result: list = [None] * len(grid)
    if overlaps.empty:
        return result

    area_by_value = overlaps.groupby(["cell", "value"], as_index=False)["area"].sum()
    dominant = area_by_value.loc[area_by_value.groupby("cell")["area"].idxmax()]
    for cell, value in zip(dominant["cell"], dominant["value"], strict=True):
        result[cell] = value

    return result
