import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.services import query_service, scoring


class FakeResult:
    def __init__(self, rows):
        self.rows = rows

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return self.rows

    def scalar_one(self):
        return self.rows[0]


class FakeConnection:
    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def execute(self, sql, params=None):
        self.calls.append((sql, params))
        return FakeResult(self.rows)

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class FakeEngine:
    def __init__(self, rows):
        self.conn = FakeConnection(rows)

    def connect(self):
        return self.conn


class QueryServiceMoreTests(unittest.TestCase):
    def test_classify_thresholds(self):
        self.assertEqual(scoring.classify(0.66), "GREEN")
        self.assertEqual(scoring.classify(0.33), "YELLOW")
        self.assertEqual(scoring.classify(0.32), "RED")

    def test_query_stats_aggregates_in_the_database(self):
        row = SimpleNamespace(
            _mapping={
                "count": 1,
                "green": 1,
                "yellow": 0,
                "red": 0,
                "avg_score": 0.8,
                "min_score": 0.8,
                "max_score": 0.8,
            }
        )
        engine = FakeEngine([row])

        with patch.object(query_service, "engine", engine):
            stats = query_service.query_stats(layer_name="detail", county="Kauno apskritis")

        sql, params = engine.conn.calls[0]
        self.assertNotIn("ST_AsGeoJSON", str(sql))
        self.assertEqual(params["county"], "Kauno apskritis")
        self.assertEqual(stats["layer"], "detail")
        self.assertEqual(stats["green"], 1)
        self.assertEqual(stats["avg_score"], 0.8)

    def test_query_grid_returns_the_json_built_by_the_database(self):
        engine = FakeEngine(['{"type":"FeatureCollection","features":[]}'])

        with patch.object(query_service, "engine", engine):
            result = query_service.query_grid(limit=5, compact=True)

        self.assertEqual(result, '{"type":"FeatureCollection","features":[]}')
        (workers_sql, _), (sql, params) = engine.conn.calls
        self.assertIn("max_parallel_workers_per_gather", str(workers_sql))
        self.assertIn("LIMIT :limit", str(sql))
        self.assertEqual(params["limit"], 5)
        self.assertEqual(
            (params["w_restr_rounded"], params["w_soil_rounded"], params["w_road_rounded"]),
            (0.4, 0.3, 0.3),
        )

    def test_get_counties_returns_strings(self):
        engine = FakeEngine([SimpleNamespace(_mapping={"county": "Vilniaus apskritis"})])

        with patch.object(query_service, "engine", engine):
            self.assertEqual(query_service.get_counties(), ["Vilniaus apskritis"])

    def test_query_distribution_handles_missing_row_and_values(self):
        with patch.object(query_service, "engine", FakeEngine([])):
            self.assertEqual(
                query_service.query_distribution("coarse"), {"layer": "coarse", "count": 0}
            )

        row = SimpleNamespace(
            _mapping={
                "cnt": 2,
                "forest_pct_min": 0.2,
                "forest_pct_max": 0.8,
                "forest_pct_avg": 0.5,
                "restrictions_index_min": None,
                "restrictions_index_max": None,
                "restrictions_index_avg": None,
                "soil_index_min": 0.1,
                "soil_index_max": 0.9,
                "soil_index_avg": 0.4,
                "road_score_min": 0.3,
                "road_score_max": 0.7,
                "road_score_avg": 0.5,
            }
        )

        with patch.object(query_service, "engine", FakeEngine([row])):
            result = query_service.query_distribution("coarse")

        self.assertEqual(result["count"], 2)
        self.assertEqual(result["restrictions_index"]["min"], 0.0)
        self.assertEqual(result["soil_index"]["max"], 0.9)


if __name__ == "__main__":
    unittest.main()
