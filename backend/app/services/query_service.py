from sqlalchemy import text

from app.config import LT_BOUNDARY_WKT
from app.database import engine
from app.forest_cells import CELL_COLUMNS, MIN_FOREST_PCT, NUMERIC_COLUMNS
from app.services.admin_areas import COUNTY_BY_MUNICIPALITY
from app.services.scoring import (
    DEFAULT_RESTRICTIONS_WEIGHT,
    DEFAULT_ROAD_WEIGHT,
    DEFAULT_SOIL_WEIGHT,
    FINAL_SCORE_SQL,
    GREEN_THRESHOLD,
    YELLOW_THRESHOLD,
    normalize_weights,
)
from app.utils.geo import parse_bbox_string

DISTRIBUTION_COLUMNS = ("forest_pct", "restrictions_index", "soil_index", "road_score")

# 6 decimal places of a degree are about 0.1 m, more than enough for the map.
GEOJSON_DECIMALS = 6

# Parallel database workers that build one map response.
GRID_QUERY_WORKERS = 4

# Numeric properties that the map uses; a compact response leaves out the rest.
COMPACT_NUMERIC_COLUMNS = ("forest_pct", "restrictions_index", "soil_index", "road_score")


def build_grid_filters(
    layer_name: str,
    bbox: str | None,
    county: str | None,
    min_score: float | None,
    max_score: float | None,
    w_restr: float,
    w_soil: float,
    w_road: float,
) -> tuple[list[str], dict]:
    where_parts = [
        "layer = :layer",
        "ST_Intersects(geometry, ST_GeomFromText(:lt_boundary, 3346))",
        f"COALESCE(forest_pct, 0) >= {MIN_FOREST_PCT}",
    ]

    params = {
        "layer": layer_name,
        "lt_boundary": LT_BOUNDARY_WKT,
        "w_restr": w_restr,
        "w_soil": w_soil,
        "w_road": w_road,
    }

    if bbox:
        minx, miny, maxx, maxy = parse_bbox_string(bbox)
        where_parts.append("geometry && ST_MakeEnvelope(:minx, :miny, :maxx, :maxy, 3346)")
        params.update(
            {
                "minx": minx,
                "miny": miny,
                "maxx": maxx,
                "maxy": maxy,
            }
        )

    if county:
        where_parts.append("county = :county")
        params["county"] = county

    if min_score is not None:
        where_parts.append(f"{FINAL_SCORE_SQL} >= :min_score")
        params["min_score"] = float(min_score)

    if max_score is not None:
        where_parts.append(f"{FINAL_SCORE_SQL} <= :max_score")
        params["max_score"] = float(max_score)

    return where_parts, params


# Spelling of municipality names is normalized as in normalize_municipality_name().
MUNICIPALITY_SQL = r"""
    NULLIF(
        btrim(regexp_replace(
            btrim(regexp_replace(cells.municipality, '^\s+|\s+$', '', 'g'), '"'),
            '\s+', ' ', 'g'
        )),
        ''
    )
"""


def build_county_map_sql() -> str:
    rows = ", ".join(
        f"('{municipality}', '{county}')" for municipality, county in COUNTY_BY_MUNICIPALITY.items()
    )
    return f"county_map (municipality, county) AS (VALUES {rows})"


def build_feature_properties(compact: bool) -> list[tuple[str, str]]:
    """(name, SQL expression) of every feature property, in the order of the response."""
    numeric = [(column, f"COALESCE(cells.{column}, 0)") for column in NUMERIC_COLUMNS]
    score = "COALESCE(cells.final_score, 0)"

    if compact:
        # Only what the map shows; 6 decimals are far below the 2 decimals that are displayed.
        # The final score keeps its full precision because it decides the class of the cell.
        numeric = [
            (name, f"round(({sql})::numeric, 6)::float8")
            for name, sql in numeric
            if name in COMPACT_NUMERIC_COLUMNS
        ]

    properties = [
        ("layer", "cells.layer"),
        *numeric,
        ("forest_type", "cells.forest_type"),
        ("municipality", "cells.municipality_name"),
        ("county", "COALESCE(NULLIF(cells.county, ''), county_map.county)"),
        ("final_score", score),
    ]

    if not compact:
        properties += [
            (
                "class",
                f"""CASE
                    WHEN {score} >= {GREEN_THRESHOLD} THEN 'GREEN'
                    WHEN {score} >= {YELLOW_THRESHOLD} THEN 'YELLOW'
                    ELSE 'RED'
                END""",
            ),
            (
                "weights",
                """json_build_object(
                    'restrictions', CAST(:w_restr_rounded AS double precision),
                    'soil', CAST(:w_soil_rounded AS double precision),
                    'road', CAST(:w_road_rounded AS double precision)
                )""",
            ),
        ]

    return properties


def build_grid_query(where_parts: list[str], limit: int | None, compact: bool = False) -> str:
    """The whole GeoJSON FeatureCollection is built by PostgreSQL and returned as one text value.

    Building tens of thousands of features in Python took seconds; the database does it in a
    fraction of that time. Without `compact` the structure is the same as before.
    """
    limit_sql = "LIMIT :limit" if limit is not None and limit > 0 else ""
    properties = ",\n".join(f"'{name}', {sql}" for name, sql in build_feature_properties(compact))

    return f"""
        WITH {build_county_map_sql()},
        cells AS (
            SELECT
                id,
                layer,
                {", ".join(CELL_COLUMNS)},
                {FINAL_SCORE_SQL} AS final_score,
                geometry
            FROM forest_cells
            WHERE {" AND ".join(where_parts)}
            {limit_sql}
        ),
        named AS (
            SELECT cells.*, {MUNICIPALITY_SQL} AS municipality_name
            FROM cells
        )
        -- string_agg, unlike json_agg, runs in parallel workers (PostgreSQL 16+).
        SELECT
            '{{"type":"FeatureCollection","features":['
            || COALESCE(string_agg(json_build_object(
                'type', 'Feature',
                'id', cells.id::text,
                'properties', json_build_object({properties}),
                'geometry', ST_AsGeoJSON(
                    ST_Transform(cells.geometry, 4326), {GEOJSON_DECIMALS}
                )::json
            )::text, ','), '')
            || ']}}' AS feature_collection
        FROM named AS cells
        LEFT JOIN county_map ON county_map.municipality = cells.municipality_name
    """


def build_stats_query(where_parts: list[str]) -> str:
    return f"""
        WITH scored AS (
            SELECT {FINAL_SCORE_SQL} AS score
            FROM forest_cells
            WHERE {" AND ".join(where_parts)}
        )
        SELECT
            COUNT(*) AS count,
            COUNT(*) FILTER (WHERE score >= {GREEN_THRESHOLD}) AS green,
            COUNT(*) FILTER (
                WHERE score >= {YELLOW_THRESHOLD} AND score < {GREEN_THRESHOLD}
            ) AS yellow,
            COUNT(*) FILTER (WHERE score < {YELLOW_THRESHOLD}) AS red,
            AVG(score) AS avg_score,
            MIN(score) AS min_score,
            MAX(score) AS max_score
        FROM scored
    """


def build_distribution_query() -> str:
    aggregates = ",\n            ".join(
        f"MIN({column}) AS {column}_min, "
        f"MAX({column}) AS {column}_max, "
        f"AVG({column}) AS {column}_avg"
        for column in DISTRIBUTION_COLUMNS
    )
    return f"""
        SELECT
            COUNT(*) AS cnt,
            {aggregates}
        FROM forest_cells
        WHERE layer = :layer
    """


def float_or_zero(value) -> float:
    return 0.0 if value is None else float(value)


def serialize_stats(row) -> dict:
    mapping = row._mapping
    stats = {
        "count": int(mapping["count"]),
        "green": int(mapping["green"]),
        "yellow": int(mapping["yellow"]),
        "red": int(mapping["red"]),
        "avg_score": round(float_or_zero(mapping["avg_score"]), 4),
    }

    if stats["count"]:
        stats["min_score"] = round(float(mapping["min_score"]), 4)
        stats["max_score"] = round(float(mapping["max_score"]), 4)

    return stats


def get_counties() -> list[str]:
    with engine.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT DISTINCT county
                FROM forest_cells
                WHERE county IS NOT NULL
                  AND county <> ''
                ORDER BY county
            """)
        ).fetchall()

    return [str(row._mapping["county"]) for row in rows]


def query_grid(
    layer_name: str = "coarse",
    bbox: str | None = None,
    county: str | None = None,
    min_score: float | None = None,
    max_score: float | None = None,
    limit: int | None = None,
    w_restr: float = DEFAULT_RESTRICTIONS_WEIGHT,
    w_soil: float = DEFAULT_SOIL_WEIGHT,
    w_road: float = DEFAULT_ROAD_WEIGHT,
    compact: bool = False,
) -> str:
    """GeoJSON FeatureCollection of the cells, as JSON text."""
    w_restr, w_soil, w_road = normalize_weights(w_restr, w_soil, w_road)
    where_parts, params = build_grid_filters(
        layer_name=layer_name,
        bbox=bbox,
        county=county,
        min_score=min_score,
        max_score=max_score,
        w_restr=w_restr,
        w_soil=w_soil,
        w_road=w_road,
    )
    params.update(
        {
            "w_restr_rounded": round(w_restr, 4),
            "w_soil_rounded": round(w_soil, 4),
            "w_road_rounded": round(w_road, 4),
        }
    )
    if limit is not None and limit > 0:
        params["limit"] = int(limit)

    with engine.connect() as conn:
        # Applies to this transaction only; more workers did not make it noticeably faster.
        conn.execute(text(f"SET LOCAL max_parallel_workers_per_gather = {GRID_QUERY_WORKERS}"))
        return conn.execute(
            text(build_grid_query(where_parts, limit, compact)), params
        ).scalar_one()


def query_stats(
    layer_name: str = "coarse",
    bbox: str | None = None,
    county: str | None = None,
    min_score: float | None = None,
    max_score: float | None = None,
    w_restr: float = DEFAULT_RESTRICTIONS_WEIGHT,
    w_soil: float = DEFAULT_SOIL_WEIGHT,
    w_road: float = DEFAULT_ROAD_WEIGHT,
) -> dict:
    w_restr, w_soil, w_road = normalize_weights(w_restr, w_soil, w_road)
    where_parts, params = build_grid_filters(
        layer_name=layer_name,
        bbox=bbox,
        county=county,
        min_score=min_score,
        max_score=max_score,
        w_restr=w_restr,
        w_soil=w_soil,
        w_road=w_road,
    )

    with engine.connect() as conn:
        row = conn.execute(text(build_stats_query(where_parts)), params).fetchone()

    return {"layer": layer_name, **serialize_stats(row)}


def query_distribution(layer_name: str = "coarse") -> dict:
    with engine.connect() as conn:
        row = conn.execute(text(build_distribution_query()), {"layer": layer_name}).fetchone()

    if not row:
        return {"layer": layer_name, "count": 0}

    mapping = row._mapping
    return {
        "layer": layer_name,
        "count": int(mapping["cnt"] or 0),
        **{
            column: {
                bound: float_or_zero(mapping[f"{column}_{bound}"])
                for bound in ("min", "max", "avg")
            }
            for column in DISTRIBUTION_COLUMNS
        },
    }
