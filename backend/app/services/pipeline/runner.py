"""Parallel analysis of all tiles of a layer."""

import logging
import multiprocessing
import threading
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import geopandas as gpd

from app.config import (
    CRS_METRIC,
    DEFAULT_COARSE_GRID_SIZE_M,
    DEFAULT_COARSE_TILE_SIZE_M,
    DEFAULT_DETAIL_GRID_SIZE_M,
    DEFAULT_DETAIL_TILE_SIZE_M,
    GDB_VMT,
    LAYER_FOREST,
    ensure_cache_dirs,
    get_metadata_path,
    get_tile_index_geojson_path,
    get_tile_index_path,
    get_tiles_dir,
)
from app.services.pipeline.geometry import (
    Bounds,
    align_tile_size,
    build_tiles,
    filter_by_bounds,
    prepare_layer,
)
from app.services.pipeline.readers import read_layer
from app.services.pipeline.status import build_analysis_metadata, write_metadata, write_status
from app.services.pipeline.tiles import process_tile
from app.utils.geo import parse_bbox_string

logger = logging.getLogger(__name__)

# Two analyses must not write to the same cache at once.
_analysis_lock = threading.Lock()


def resolve_analysis_sizes(
    layer_name: str,
    grid_size: int | None,
    tile_size: int | None,
) -> tuple[int, int]:
    if grid_size is None:
        grid_size = (
            DEFAULT_DETAIL_GRID_SIZE_M if layer_name == "detail" else DEFAULT_COARSE_GRID_SIZE_M
        )
    if tile_size is None:
        tile_size = (
            DEFAULT_DETAIL_TILE_SIZE_M if layer_name == "detail" else DEFAULT_COARSE_TILE_SIZE_M
        )
    return grid_size, align_tile_size(grid_size, tile_size)


def clear_old_tiles(layer_name: str) -> None:
    tiles_dir = get_tiles_dir(layer_name)
    if tiles_dir.exists():
        for f in tiles_dir.glob("*"):
            if f.is_file():
                f.unlink()


def clear_analysis_cache(layer_name: str) -> None:
    clear_old_tiles(layer_name)
    for path in [
        get_tile_index_path(layer_name),
        get_tile_index_geojson_path(layer_name),
        get_metadata_path(layer_name),
    ]:
        path.unlink(missing_ok=True)


def fail(layer_name: str, message: str) -> dict:
    write_status(layer_name, "error", message)
    return {"ok": False, "layer": layer_name, "message": message}


def process_tiles(
    tiles: list[Bounds],
    layer_name: str,
    grid_size: int,
    simplify_tol_m: float,
    max_workers: int,
) -> list[dict]:
    total = len(tiles)
    progress = {"tiles_total": total, "max_workers": max_workers}
    write_status(layer_name, "running", f"Processing {total} tiles in parallel...", progress)

    results = []
    # The API calls this from a worker thread, where forking the process is not safe.
    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(max_workers=max_workers, mp_context=context) as executor:
        futures = {
            executor.submit(process_tile, tile, layer_name, grid_size, simplify_tol_m): tile
            for tile in tiles
        }

        for done, future in enumerate(as_completed(futures), start=1):
            try:
                result = future.result()
                if result is not None:
                    results.append(result)
            except Exception as exc:
                logger.warning("Failed tile %s: %s", futures[future], exc)

            write_status(
                layer_name,
                "running",
                f"Processed {done}/{total} tiles",
                {"tiles_done": done, **progress},
            )

    return results


def write_tile_index(layer_name: str, tile_index: gpd.GeoDataFrame) -> str:
    try:
        tile_index.to_parquet(get_tile_index_path(layer_name), index=False)
        return "parquet"
    except Exception:
        tile_index.to_file(get_tile_index_geojson_path(layer_name), driver="GeoJSON")
        return "geojson"


def process_analysis(
    layer_name: str,
    grid_size: int | None,
    tile_size: int | None,
    simplify_tol_m: float,
    max_workers: int,
    clear_cache: bool,
    bbox: str | None,
) -> dict:
    with _analysis_lock:
        return _process_analysis(
            layer_name, grid_size, tile_size, simplify_tol_m, max_workers, clear_cache, bbox
        )


def _process_analysis(
    layer_name: str,
    grid_size: int | None,
    tile_size: int | None,
    simplify_tol_m: float,
    max_workers: int,
    clear_cache: bool,
    bbox: str | None,
) -> dict:
    grid_size, tile_size = resolve_analysis_sizes(layer_name, grid_size, tile_size)

    t0 = time.perf_counter()
    ensure_cache_dirs(layer_name)
    write_status(layer_name, "running", "Reading area layer...")

    if clear_cache:
        clear_analysis_cache(layer_name)

    bbox_bounds = parse_bbox_string(bbox) if bbox else None
    forest = read_layer(GDB_VMT, LAYER_FOREST, bbox_bounds=bbox_bounds)
    forest = filter_by_bounds(prepare_layer(forest, simplify_tol_m), bbox_bounds)
    if forest.empty:
        return fail(layer_name, "No area after bbox filtering.")

    write_status(layer_name, "running", "Building tiles...")
    tiles = build_tiles(forest, tile_size, bbox_bounds)

    results = process_tiles(tiles, layer_name, grid_size, simplify_tol_m, max_workers)
    if not results:
        return fail(layer_name, "No results generated.")

    tile_index = gpd.GeoDataFrame(results, geometry="geometry", crs=CRS_METRIC)
    metadata = build_analysis_metadata(
        layer_name=layer_name,
        grid_size=grid_size,
        tile_size=tile_size,
        simplify_tol_m=simplify_tol_m,
        max_workers=max_workers,
        tile_index=tile_index,
        tile_index_storage=write_tile_index(layer_name, tile_index),
        total_seconds=time.perf_counter() - t0,
        bbox=bbox,
    )

    write_metadata(layer_name, metadata)
    write_status(layer_name, "done", "Analysis completed.", metadata)
    return metadata
