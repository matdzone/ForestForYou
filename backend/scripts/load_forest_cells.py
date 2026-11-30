"""Loads the map cells (forest_cells) from a plain SQL dump of another database.

Only the forest_cells table is restored and the current one is replaced. Users, plans and
payments in the dump are skipped: they belong to other people and would overwrite local accounts.

Usage:
    python scripts/load_forest_cells.py                  # ../data/forestdb.sql
    python scripts/load_forest_cells.py path/to/dump.sql
    python scripts/load_forest_cells.py --dry-run         # only count the statements

The dump has to be made with INSERT statements (pg_dump --inserts or the pgAdmin query tool),
not with COPY.
"""

import argparse
import sys
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text

from app.config import DATA_DIR
from app.services.admin_areas import COUNTY_BY_MUNICIPALITY

DEFAULT_DUMP = DATA_DIR / "forestdb.sql"
TABLE_MARKERS = ("public.forest_cells", "forest_cells_id_seq")
BATCH_SIZE = 2000

PREPARE = (
    "CREATE EXTENSION IF NOT EXISTS postgis",
    "DROP TABLE IF EXISTS public.forest_cells CASCADE",
    "DROP SEQUENCE IF EXISTS public.forest_cells_id_seq",
)
# The map is filtered by county; the index is not a part of older dumps.
FINISH = ("CREATE INDEX IF NOT EXISTS idx_forest_cells_county ON public.forest_cells (county)",)

# Older analyses did not know the county of some municipalities (e.g. Raseiniai), so the county
# filter of the map missed those cells. The county is derived from the municipality.
FILL_MISSING_COUNTIES = """
    UPDATE public.forest_cells
    SET county = %(county)s
    WHERE county IS NULL AND municipality = %(municipality)s
"""


def fill_missing_counties(cursor) -> None:
    cursor.executemany(
        FILL_MISSING_COUNTIES,
        [
            {"municipality": municipality, "county": county}
            for municipality, county in COUNTY_BY_MUNICIPALITY.items()
        ],
    )


def read_statements(lines: Iterable[str]) -> Iterator[str]:
    """SQL statements of a pg_dump file; a statement ends with a line that ends with ';'."""
    buffer: list[str] = []
    for line in lines:
        if not buffer and (not line.strip() or line.startswith("--")):
            continue
        buffer.append(line.rstrip("\r\n"))
        if line.rstrip().endswith(";"):
            yield "\n".join(buffer)
            buffer = []

    if buffer and "".join(buffer).strip():
        raise ValueError("The dump ends in the middle of a statement.")


def is_forest_cells_statement(statement: str) -> bool:
    if statement.startswith("COPY "):
        raise ValueError("COPY dumps are not supported, create the dump with INSERT statements.")
    return any(marker in statement for marker in TABLE_MARKERS)


def forest_cells_statements(lines: Iterable[str]) -> Iterator[str]:
    return (
        statement for statement in read_statements(lines) if is_forest_cells_statement(statement)
    )


def batches(statements: Iterable[str], size: int) -> Iterator[list[str]]:
    batch: list[str] = []
    for statement in statements:
        batch.append(statement)
        if len(batch) == size:
            yield batch
            batch = []
    if batch:
        yield batch


def statement_kind(statement: str) -> str:
    return " ".join(statement.split()[:2])


def load(engine, dump: Path) -> int:
    """Replaces forest_cells in one transaction; returns the number of statements."""
    executed = 0
    connection = engine.raw_connection()
    try:
        with connection.cursor() as cursor, open(dump, encoding="utf-8") as lines:
            for statement in PREPARE:
                cursor.execute(statement)
            for batch in batches(forest_cells_statements(lines), BATCH_SIZE):
                cursor.execute("\n".join(batch))
                executed += len(batch)
                print(f"\r[LOAD] {executed} statements", end="", flush=True)
            fill_missing_counties(cursor)
            for statement in FINISH:
                cursor.execute(statement)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

    print()
    return executed


def print_summary(engine) -> None:
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT layer, COUNT(*) AS cells, COUNT(municipality) AS municipality,
                       COUNT(county) AS county, COUNT(forest_type) AS forest_type
                FROM forest_cells
                GROUP BY layer
                ORDER BY layer
                """
            )
        ).fetchall()

    for row in rows:
        values = row._mapping
        print(
            f"[OK] {values['layer']}: {values['cells']} cells, with municipality "
            f"{values['municipality']}, county {values['county']}, "
            f"forest type {values['forest_type']}"
        )


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("dump", nargs="?", type=Path, default=DEFAULT_DUMP, help="SQL dump")
    parser.add_argument("--dry-run", action="store_true", help="Do not change the database")
    return parser.parse_args(argv)


def main(argv=None) -> None:
    args = parse_args(argv)
    if not args.dump.is_file():
        raise SystemExit(f"Dump not found: {args.dump}")

    if args.dry_run:
        with open(args.dump, encoding="utf-8") as lines:
            kinds = Counter(statement_kind(s) for s in forest_cells_statements(lines))
        for kind, count in kinds.most_common():
            print(f"[DRY RUN] {count:7d}  {kind}")
        print("[DRY RUN] The database was not changed.")
        return

    from app.database import engine

    print(f"[READ] {args.dump}")
    load(engine, args.dump)
    print_summary(engine)
    print("[DONE] forest_cells replaced.")


if __name__ == "__main__":
    main()
