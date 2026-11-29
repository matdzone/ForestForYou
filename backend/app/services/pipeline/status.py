"""Status and metadata files that describe the latest analysis of a layer."""

import json
import time
from pathlib import Path

import geopandas as gpd

from app.config import get_metadata_path, get_status_path

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def read_json(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_status(layer_name: str, status: str, message: str, extra: dict | None = None) -> None:
    payload = {
        "layer": layer_name,
        "status": status,
        "message": message,
        "updated_at": time.strftime(TIMESTAMP_FORMAT),
    }
    if extra:
        payload.update(extra)

    write_json(get_status_path(layer_name), payload)


def read_status(layer_name: str) -> dict:
    path = get_status_path(layer_name)
    if not path.exists():
        return {"layer": layer_name, "status": "idle", "message": "No analysis yet."}
    return read_json(path)


def write_metadata(layer_name: str, metadata: dict) -> None:
    write_json(get_metadata_path(layer_name), metadata)


def get_metadata(layer_name: str) -> dict:
    path = get_metadata_path(layer_name)
    if not path.exists():
        return {"ok": False, "layer": layer_name, "message": "No metadata yet."}
    return read_json(path)


def build_analysis_metadata(
    layer_name: str,
    grid_size: int,
    tile_size: int,
    simplify_tol_m: float,
    max_workers: int,
    tile_index: gpd.GeoDataFrame,
    tile_index_storage: str,
    total_seconds: float,
    bbox: str | None,
) -> dict:
    return {
        "ok": True,
        "layer": layer_name,
        "grid_size_m": grid_size,
        "tile_size_m": tile_size,
        "simplify_tol_m": simplify_tol_m,
        "max_workers": max_workers,
        "tiles_total": int(len(tile_index)),
        "cells_total": int(tile_index["n_cells"].sum()),
        "green_total": int(tile_index["green_count"].sum()),
        "yellow_total": int(tile_index["yellow_count"].sum()),
        "red_total": int(tile_index["red_count"].sum()),
        "tile_index_storage": tile_index_storage,
        "total_seconds": round(total_seconds, 2),
        "created_at": time.strftime(TIMESTAMP_FORMAT),
        "bbox": bbox,
    }
