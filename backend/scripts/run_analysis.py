"""Usage: python scripts/run_analysis.py [coarse|detail|both]"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.config import DEFAULT_SIMPLIFY_TOL_M, MAX_WORKERS
from app.services.pipeline import process_analysis

LAYERS = ("coarse", "detail")


def run(layer_name: str) -> None:
    print(f"[RUN] {layer_name} analysis")
    result = process_analysis(
        layer_name=layer_name,
        grid_size=None,
        tile_size=None,
        simplify_tol_m=DEFAULT_SIMPLIFY_TOL_M,
        max_workers=MAX_WORKERS,
        clear_cache=True,
        bbox=None,
    )
    print(f"[DONE] {layer_name}")
    print(result)


if __name__ == "__main__":
    mode = sys.argv[1].lower() if len(sys.argv) > 1 else "both"

    for layer in [mode] if mode in LAYERS else LAYERS:
        run(layer)
