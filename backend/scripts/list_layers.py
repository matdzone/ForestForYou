import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

import pyogrio

from app.config import GDB_DIRV, GDB_NATURA, GDB_VMT


def show(path: Path) -> None:
    print(f"\nGDB: {path}")
    print(pyogrio.list_layers(path))


if __name__ == "__main__":
    for gdb in (GDB_VMT, GDB_NATURA, GDB_DIRV):
        show(gdb)
