import json

from sqlalchemy import text

from app.config import LT_BOUNDARY_WKT
from app.database import engine
from app.forest_cells import CELL_COLUMNS, MIN_FOREST_PCT, NUMERIC_COLUMNS
from app.services.admin_areas import county_for_municipality, normalize_municipality_name
from app.services.scoring import (
    DEFAULT_RESTRICTIONS_WEIGHT,
    DEFAULT_ROAD_WEIGHT,
    DEFAULT_SOIL_WEIGHT,
    FINAL_SCORE_SQL,
    GREEN_THRESHOLD,
    YELLOW_THRESHOLD,
    classify,
    normalize_weights,
)
from app.utils.geo import parse_bbox_string

DISTRIBUTION_COLUMNS = ("forest_pct", "restrictions_index", "soil_index", "road_score")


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


def build_grid_query(where_parts: list[str], limit: int | None) -> str:
    sql = f"""
        SELECT
            id,
            layer,
            {", ".join(CELL_COLUMNS)},
            {FINAL_SCORE_SQL} AS final_score,
            ST_AsGeoJSON(ST_Transform(geometry, 4326)) AS geom_json
        FROM forest_cells
        WHERE {" AND ".join(where_parts)}
    """

    if limit is not None and limit > 0:
        sql += " LIMIT :limit"

    return sql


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


def serialize_grid_feature(row, w_restr: float, w_soil: float, w_road: float) -> dict:
    mapping = row._mapping
    score = float_or_zero(mapping["final_score"])
    municipality = normalize_municipality_name(mapping["municipality"])
    county = mapping["county"] or county_for_municipality(municipality)

    return {
        "type": "Feature",
        "id": str(mapping["id"]),
        "properties": {
            "layer": mapping["layer"],
            **{column: float_or_zero(mapping[column]) for column in NUMERIC_COLUMNS},
            "forest_type": mapping["forest_type"],
            "municipality": municipality,
            "county": county,
            "final_score": score,
            "class": classify(score),
            "weights": {
                "restrictions": round(w_restr, 4),
                "soil": round(w_soil, 4),
                "road": round(w_road, 4),
            },
        },
        "geometry": json.loads(mapping["geom_json"]),
    }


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
    sql = build_grid_query(where_parts, limit)
    if limit is not None and limit > 0:
        params["limit"] = int(limit)

    with engine.connect() as conn:
        rows = conn.execute(text(sql), params).fetchall()

    features = [
        serialize_grid_feature(row, w_restr=w_restr, w_soil=w_soil, w_road=w_road) for row in rows
    ]

    return {
        "type": "FeatureCollection",
        "features": features,
    }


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
