import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

import geopandas as gpd
import pandas as pd
from sqlalchemy import text

from app.config import CRS_METRIC, get_tiles_dir
from app.database import engine
from app.forest_cells import CELL_COLUMNS, NUMERIC_COLUMNS, TEXT_COLUMNS

TABLE_COLUMNS = ["layer", *CELL_COLUMNS, "geometry"]

# Column names that were used by older tile files.
LEGACY_COLUMNS = {
    "restr_pct": "restrictions_index",
    "soil_pct": "soil_index",
    "road_prc": "road_score",
    "forest_type_name": "forest_type",
}


def recreate_table() -> None:
    column_definitions = ",\n".join(
        [
            "id serial PRIMARY KEY",
            "layer text NOT NULL",
            *(f"{column} double precision" for column in NUMERIC_COLUMNS),
            *(f"{column} text" for column in TEXT_COLUMNS),
            "geometry geometry(Geometry, 3346)",
        ]
    )

    with engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS forest_cells"))
        conn.execute(text(f"CREATE TABLE forest_cells ({column_definitions})"))
        conn.execute(
            text("CREATE INDEX idx_forest_cells_geometry ON forest_cells USING GIST (geometry)")
        )
        conn.execute(text("CREATE INDEX idx_forest_cells_layer ON forest_cells (layer)"))
        conn.execute(text("CREATE INDEX idx_forest_cells_county ON forest_cells (county)"))

    print("[OK] Recreated forest_cells table")


def read_tile_file(file: Path) -> gpd.GeoDataFrame:
    if file.suffix.lower() == ".parquet":
        return gpd.read_parquet(file)
    return gpd.read_file(file)


def normalize_tile(gdf: gpd.GeoDataFrame, layer_name: str) -> gpd.GeoDataFrame:
    gdf = gdf.set_crs(CRS_METRIC) if gdf.crs is None else gdf.to_crs(CRS_METRIC)
    gdf["layer"] = layer_name

    for old_column, new_column in LEGACY_COLUMNS.items():
        if old_column in gdf.columns and new_column not in gdf.columns:
            gdf[new_column] = gdf[old_column]

    for column in NUMERIC_COLUMNS:
        values = gdf[column] if column in gdf.columns else pd.Series(0.0, index=gdf.index)
        gdf[column] = pd.to_numeric(values, errors="coerce").fillna(0.0)

    for column in TEXT_COLUMNS:
        if column not in gdf.columns:
            gdf[column] = None

    return gdf[TABLE_COLUMNS].copy()


def load_tile_files(folder: Path, layer_name: str) -> gpd.GeoDataFrame:
    if not folder.exists():
        print(f"[WARN] Folder not found: {folder}")
        return gpd.GeoDataFrame(geometry=[], crs=CRS_METRIC)

    files = list(folder.glob("*.parquet")) + list(folder.glob("*.geojson"))
    if not files:
        print(f"[WARN] No files found in {folder}")
        return gpd.GeoDataFrame(geometry=[], crs=CRS_METRIC)

    frames = []
    for file in files:
        print(f"[READ] {file.name}")
        gdf = read_tile_file(file)
        if not gdf.empty:
            frames.append(normalize_tile(gdf, layer_name))

    if not frames:
        return gpd.GeoDataFrame(geometry=[], crs=CRS_METRIC)

    return gpd.GeoDataFrame(pd.concat(frames, ignore_index=True), crs=CRS_METRIC)


def import_layer(layer_name: str) -> None:
    gdf = load_tile_files(get_tiles_dir(layer_name), layer_name)

    if gdf.empty:
        print(f"[WARN] No data to import for layer: {layer_name}")
        return

    print(f"[IMPORT] Layer={layer_name}, rows={len(gdf)}")

    gdf.to_postgis(
        name="forest_cells",
        con=engine,
        if_exists="append",
        index=False,
        chunksize=2000,
    )

    print(f"[DONE] Imported layer: {layer_name}")


if __name__ == "__main__":
    recreate_table()

    for layer in ("coarse", "detail"):
        import_layer(layer)

    print("[ALL DONE] Import completed.")
