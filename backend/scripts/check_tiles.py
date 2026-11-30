"""Usage: python scripts/check_tiles.py [coarse|detail]"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

import geopandas as gpd

from app.config import get_tiles_dir
from app.forest_cells import NUMERIC_COLUMNS

SCORE_COLUMNS = [*NUMERIC_COLUMNS, "final_score"]
PREVIEW_COLUMNS = [*NUMERIC_COLUMNS, "forest_type", "final_score"]


def main(layer_name: str) -> None:
    tiles_dir = get_tiles_dir(layer_name)
    files = list(tiles_dir.glob("*.parquet")) + list(tiles_dir.glob("*.geojson"))
    print("Found files:", len(files))

    if not files:
        raise SystemExit("No tile files found")

    sample = files[0]
    print("Sample file:", sample)

    if sample.suffix.lower() == ".parquet":
        gdf = gpd.read_parquet(sample)
    else:
        gdf = gpd.read_file(sample)

    print("\nColumns:")
    print(list(gdf.columns))

    print("\nHead:")
    print(gdf[[column for column in PREVIEW_COLUMNS if column in gdf.columns]].head(20))

    print("\nDescribe:")
    for column in SCORE_COLUMNS:
        if column in gdf.columns:
            values = gdf[column]
            print(column, "min=", values.min(), "max=", values.max(), "avg=", values.mean())


if __name__ == "__main__":
    main(sys.argv[1].lower() if len(sys.argv) > 1 else "coarse")
