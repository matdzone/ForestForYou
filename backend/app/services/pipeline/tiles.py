"""Scoring of a single tile and storing of its result."""

from pathlib import Path

import geopandas as gpd
from shapely.geometry import box

from app.config import (
    GDB_CLC,
    GDB_DIRV,
    GDB_NATURA,
    GDB_STATS,
    GDB_VMT,
    LAYER_AREA,
    LAYER_CLC,
    LAYER_DIRV,
    LAYER_DIRV_PROFILE,
    LAYER_FOREST,
    LAYER_MUNICIPALITY_2022,
    SHP_ROADS,
    get_tiles_dir,
)
from app.forest_cells import CELL_COLUMNS, MIN_FOREST_PCT
from app.services.pipeline.attributes import assign_admin_areas, assign_dominant_forest_type
from app.services.pipeline.geometry import (
    Bounds,
    build_grid_for_bounds,
    cover_pct_by_sindex,
    expand_bounds,
    prepare_layers,
)
from app.services.pipeline.indexes import (
    ROAD_SEARCH_DISTANCE_M,
    apply_forest_group_coverages,
    apply_score_transforms,
    calculate_preview_final_score,
    calculate_restrictions_index,
    calculate_road_score,
    calculate_vmt_index,
    combine_natura_layers,
)
from app.services.pipeline.readers import read_layer, read_vector
from app.services.pipeline.soil import (
    aggregate_profile_scores,
    build_soil_index,
    compute_profile_scores,
    compute_soil_texture_scores,
    soil_weighted_texture,
)
from app.services.scoring import classify

SOURCE_LAYERS = {
    "area": (GDB_VMT, LAYER_AREA),
    "forest": (GDB_VMT, LAYER_FOREST),
    "n2000_uk": (GDB_NATURA, "UK_teritorijos"),
    "n2000_pk": (GDB_NATURA, "PK_teritorijos"),
    "n2000_nm": (GDB_NATURA, "NM_teritorijos"),
    "n2000_dm": (GDB_NATURA, "DM_teritorijos"),
    "admin_2022": (GDB_STATS, LAYER_MUNICIPALITY_2022),
    "soil": (GDB_DIRV, LAYER_DIRV),
    "soil_profile": (GDB_DIRV, LAYER_DIRV_PROFILE),
    "clc": (GDB_CLC, LAYER_CLC),
}


def read_tile_layers(tile_bounds: Bounds, simplify_tol_m: float) -> dict[str, gpd.GeoDataFrame]:
    layers = {
        name: read_layer(path, layer_name, bbox_bounds=tile_bounds)
        for name, (path, layer_name) in SOURCE_LAYERS.items()
    }
    # The nearest road of a cell may lie outside the tile.
    layers["roads"] = read_vector(
        SHP_ROADS, bbox_bounds=expand_bounds(tile_bounds, ROAD_SEARCH_DISTANCE_M)
    )
    return prepare_layers(layers, simplify_tol_m)


def should_skip_tile_processing(layers: dict[str, gpd.GeoDataFrame]) -> bool:
    return all(layer.empty for layer in layers.values())


def score_grid(grid: gpd.GeoDataFrame, layers: dict[str, gpd.GeoDataFrame]) -> gpd.GeoDataFrame:
    n2000 = combine_natura_layers(
        layers["n2000_uk"],
        layers["n2000_pk"],
        layers["n2000_nm"],
        layers["n2000_dm"],
    )

    grid = cover_pct_by_sindex(grid, layers["forest"], "forest_pct")
    grid = cover_pct_by_sindex(grid, layers["area"], "valstybinis_pct")
    grid = cover_pct_by_sindex(grid, n2000, "n2000_pct")
    grid = apply_forest_group_coverages(grid, layers["forest"])

    grid["n2000_index"] = (1.0 - grid["n2000_pct"]).clip(0.0, 1.0)
    grid = calculate_vmt_index(grid)

    grid = soil_weighted_texture(grid, compute_soil_texture_scores(layers["soil"]))
    grid = aggregate_profile_scores(grid, compute_profile_scores(layers["soil_profile"]))
    grid = build_soil_index(grid)

    grid["road_score"] = calculate_road_score(grid, layers["roads"])
    grid = apply_score_transforms(grid)
    return calculate_restrictions_index(grid)


def process_tile(
    tile_bounds: Bounds, layer_name: str, grid_size: int, simplify_tol_m: float
) -> dict | None:
    xmin, ymin, _, _ = tile_bounds

    layers = read_tile_layers(tile_bounds, simplify_tol_m)
    if should_skip_tile_processing(layers):
        return None

    grid = build_grid_for_bounds(tile_bounds, grid_size)
    if grid.empty:
        return None
    grid["cell_local_id"] = range(len(grid))

    grid = score_grid(grid, layers)
    grid = assign_dominant_forest_type(grid, layers["clc"])
    grid = assign_admin_areas(grid, layers["admin_2022"])

    grid = grid[grid["forest_pct"] >= MIN_FOREST_PCT].copy()
    if grid.empty:
        return None

    out = build_tile_payload(calculate_preview_final_score(grid), xmin, ymin)

    out_base = get_tiles_dir(layer_name) / tile_filename(tile_bounds)
    actual_path = write_gdf_with_fallback(out, out_base)
    return build_tile_result(out, actual_path, tile_bounds)


def tile_filename(tile_bounds: Bounds) -> str:
    xmin, ymin, xmax, ymax = tile_bounds
    return f"tile_{int(xmin)}_{int(ymin)}_{int(xmax)}_{int(ymax)}"


def write_gdf_with_fallback(gdf: gpd.GeoDataFrame, out_base: Path) -> str:
    out_base.parent.mkdir(parents=True, exist_ok=True)
    parquet_path = out_base.with_suffix(".parquet")
    geojson_path = out_base.with_suffix(".geojson")
    try:
        gdf.to_parquet(parquet_path, index=False)
        return str(parquet_path)
    except Exception:
        gdf.to_file(geojson_path, driver="GeoJSON")
        return str(geojson_path)


def build_tile_payload(grid: gpd.GeoDataFrame, xmin: float, ymin: float) -> gpd.GeoDataFrame:
    grid = grid.copy()
    grid["tile_xmin"] = xmin
    grid["tile_ymin"] = ymin

    return grid[
        ["geometry", "cell_local_id", *CELL_COLUMNS, "final_score", "tile_xmin", "tile_ymin"]
    ].copy()


def build_tile_result(out: gpd.GeoDataFrame, actual_path: str, tile_bounds: Bounds) -> dict:
    xmin, ymin, xmax, ymax = tile_bounds
    class_counts = out["final_score"].apply(classify).value_counts()
    return {
        "tile_path": actual_path,
        "xmin": xmin,
        "ymin": ymin,
        "xmax": xmax,
        "ymax": ymax,
        "n_cells": int(len(out)),
        "avg_score": float(out["final_score"].mean()) if len(out) else 0.0,
        "green_count": int(class_counts.get("GREEN", 0)),
        "yellow_count": int(class_counts.get("YELLOW", 0)),
        "red_count": int(class_counts.get("RED", 0)),
        "geometry": box(xmin, ymin, xmax, ymax),
    }
