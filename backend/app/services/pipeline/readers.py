"""Reading of the source GIS layers in the metric CRS."""

from pathlib import Path

import geopandas as gpd

from app.config import CRS_METRIC


def empty_layer() -> gpd.GeoDataFrame:
    return gpd.GeoDataFrame(geometry=[], crs=CRS_METRIC)


def to_metric_2d(gdf) -> gpd.GeoDataFrame:
    if "geometry" not in gdf.columns:
        return empty_layer()

    gdf = gdf.set_crs(CRS_METRIC) if gdf.crs is None else gdf.to_crs(CRS_METRIC)
    gdf["geometry"] = gdf.geometry.force_2d()
    return gdf


def read_layer(gdb_path: Path, layer_name: str, bbox_bounds=None) -> gpd.GeoDataFrame:
    return to_metric_2d(
        gpd.read_file(gdb_path, engine="pyogrio", layer=layer_name, bbox=bbox_bounds)
    )


def read_vector(path: Path, bbox_bounds=None) -> gpd.GeoDataFrame:
    if not path.exists():
        return empty_layer()

    return to_metric_2d(gpd.read_file(path, bbox=bbox_bounds))[["geometry"]].copy()
