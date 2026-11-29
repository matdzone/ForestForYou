import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

import geopandas as gpd

from app.config import GDB_DIRV

LAYERS = ("konturas", "profilis", "apreptis_db")


def main() -> None:
    for layer_name in LAYERS:
        print(f"\n--- LAYER: {layer_name} ---")
        try:
            gdf = gpd.read_file(GDB_DIRV, layer=layer_name, rows=5)
            print("Columns:")
            print(list(gdf.columns))
            print("\nHead:")
            print(gdf.head())
        except Exception as exc:
            print("ERROR:", exc)


if __name__ == "__main__":
    main()
