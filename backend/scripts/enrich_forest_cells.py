"""Fills municipality, county and forest type of the cells that are already in PostGIS.

Useful when the cells were imported without these attributes (for example from an old dump),
because the full analysis also needs the soil data.

Usage:
    python scripts/enrich_forest_cells.py --municipalities savivaldybes.json
    python scripts/enrich_forest_cells.py --municipalities savivaldybes.json \\
        --clc U2018_CLC2018_V2020_20u1.gpkg --dry-run

Municipality boundaries: Registrų centras, https://data.gov.lt/datasets/1345/ (CC BY 4.0).
Forest types: CORINE Land Cover 2018, https://land.copernicus.eu/en/products/corine-land-cover
Any format that GDAL reads is accepted (GeoJSON, ESRI JSON, Shapefile, GeoPackage, File GDB).
"""

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

import geopandas as gpd
import pandas as pd
from shapely.geometry import box
from sqlalchemy import Column, Integer, MetaData, Table, Text, insert, text

from app.config import CRS_METRIC, LAYER_CLC
from app.services.admin_areas import canonical_municipality_name
from app.services.pipeline.attributes import (
    MUNICIPALITY_COLUMN,
    assign_admin_areas,
    assign_dominant_forest_type,
)
from app.services.pipeline.geometry import fix_invalid

MUNICIPALITY_FIELD_CANDIDATES = (
    MUNICIPALITY_COLUMN,
    "SAV_PAV",
    "SAV_PAVADINIMAS",
    "pavadinimas",
    "PAVADINIMAS",
    "name",
    "NAME",
)
ATTRIBUTE_COLUMNS = ("municipality", "county", "forest_type")


def to_metric(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    # Lithuanian data without a CRS is in LKS94, the same assumption as in the pipeline.
    return gdf.set_crs(CRS_METRIC) if gdf.crs is None else gdf.to_crs(CRS_METRIC)


def find_field(gdf: gpd.GeoDataFrame, requested: str | None) -> str:
    if requested:
        if requested not in gdf.columns:
            raise SystemExit(f"Field '{requested}' not found. Available: {list(gdf.columns)}")
        return requested

    for candidate in MUNICIPALITY_FIELD_CANDIDATES:
        if candidate in gdf.columns:
            return candidate

    raise SystemExit(
        "Municipality name field not found, pass --municipality-field. "
        f"Available: {list(gdf.columns)}"
    )


def prepare_municipalities(
    gdf: gpd.GeoDataFrame, field: str | None = None
) -> tuple[gpd.GeoDataFrame, list[str]]:
    """Boundaries with canonical names in MUNICIPALITY_COLUMN, and the names that did not match."""
    source_field = find_field(gdf, field)
    gdf = to_metric(gdf)

    names = gdf[source_field].map(canonical_municipality_name)
    unknown = sorted({str(value) for value in gdf.loc[names.isna(), source_field]})

    prepared = gpd.GeoDataFrame({MUNICIPALITY_COLUMN: names}, geometry=gdf.geometry, crs=CRS_METRIC)
    return fix_invalid(prepared[names.notna()]), unknown


def read_clc(path: Path, layer: str | None, bounds) -> gpd.GeoDataFrame:
    # The bbox is reprojected to the CRS of the file (EPSG:3035 for CORINE).
    bbox = gpd.GeoSeries([box(*bounds)], crs=CRS_METRIC)
    return fix_invalid(to_metric(gpd.read_file(path, layer=layer, bbox=bbox, engine="pyogrio")))


def enrich_cells(
    cells: gpd.GeoDataFrame,
    municipalities: gpd.GeoDataFrame | None = None,
    clc: gpd.GeoDataFrame | None = None,
) -> pd.DataFrame:
    """Attributes for every cell id, with the same rules as in the analysis."""
    result = pd.DataFrame({"id": cells["id"].to_numpy()})

    if municipalities is not None:
        areas = assign_admin_areas(cells, municipalities)
        result["municipality"] = areas["municipality"].to_numpy()
        result["county"] = areas["county"].to_numpy()

    if clc is not None:
        result["forest_type"] = assign_dominant_forest_type(cells, clc)["forest_type"].to_numpy()

    # Missing values are stored as NULL.
    return result.astype(object).where(result.notna(), None)


def load_cells(engine, layer: str | None) -> gpd.GeoDataFrame:
    sql = "SELECT id, geometry FROM forest_cells"
    params = {}
    if layer:
        sql += " WHERE layer = :layer"
        params["layer"] = layer

    with engine.connect() as conn:
        cells = gpd.read_postgis(text(sql), conn, geom_col="geometry", params=params)

    return to_metric(cells)


def save_attributes(engine, attributes: pd.DataFrame) -> None:
    columns = [column for column in ATTRIBUTE_COLUMNS if column in attributes.columns]
    assignments = ", ".join(f"{column} = e.{column}" for column in columns)

    # Rows are inserted in batches into a temporary table, then copied with a single UPDATE.
    enrichment = Table(
        "enrichment",
        MetaData(),
        Column("id", Integer, primary_key=True),
        *(Column(column, Text) for column in columns),
        prefixes=["TEMPORARY"],
        postgresql_on_commit="DROP",
    )

    with engine.begin() as conn:
        conn.execute(
            text(
                "ALTER TABLE forest_cells "
                + ", ".join(f"ADD COLUMN IF NOT EXISTS {column} text" for column in columns)
            )
        )
        enrichment.create(conn)
        conn.execute(insert(enrichment), attributes[["id", *columns]].to_dict("records"))
        conn.execute(
            text(f"UPDATE forest_cells f SET {assignments} FROM enrichment e WHERE f.id = e.id")
        )


def print_summary(attributes: pd.DataFrame) -> None:
    print(f"[OK] Cells: {len(attributes)}")
    for column in ATTRIBUTE_COLUMNS:
        if column not in attributes.columns:
            continue
        values = attributes[column]
        print(f"[OK] {column}: {values.notna().sum()} of {len(values)} cells")
        for value, count in Counter(values.dropna()).most_common(5):
            print(f"       {count:7d}  {value}")


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--municipalities", type=Path, help="Municipality boundaries")
    parser.add_argument("--municipality-field", help="Field with the municipality name")
    parser.add_argument("--clc", type=Path, help="CORINE Land Cover 2018 vector data")
    parser.add_argument("--clc-layer", default=None, help=f"CORINE layer (e.g. {LAYER_CLC})")
    parser.add_argument("--layer", choices=["coarse", "detail"], help="Only one grid layer")
    parser.add_argument("--dry-run", action="store_true", help="Do not change the database")
    args = parser.parse_args(argv)

    if not args.municipalities and not args.clc:
        parser.error("pass --municipalities, --clc or both")
    return args


def main(argv=None) -> None:
    args = parse_args(argv)

    from app.database import engine

    cells = load_cells(engine, args.layer)
    print(f"[READ] {len(cells)} cells")
    if cells.empty:
        return

    municipalities = None
    if args.municipalities:
        municipalities, unknown = prepare_municipalities(
            gpd.read_file(args.municipalities), args.municipality_field
        )
        print(f"[READ] {len(municipalities)} municipality boundaries")
        if unknown:
            print(f"[WARN] Unknown municipality names, left empty: {unknown}")

    clc = None
    if args.clc:
        clc = read_clc(args.clc, args.clc_layer, cells.total_bounds)
        print(f"[READ] {len(clc)} CORINE polygons around the cells")

    attributes = enrich_cells(cells, municipalities, clc)
    print_summary(attributes)

    if args.dry_run:
        print("[DRY RUN] The database was not changed.")
        return

    save_attributes(engine, attributes)
    print("[DONE] forest_cells updated.")


if __name__ == "__main__":
    main()
