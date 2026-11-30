import re
import unittest
from types import SimpleNamespace

from app.services import query_service


class QueryServiceTests(unittest.TestCase):
    def test_normalize_weights_scales_to_one(self):
        weights = query_service.normalize_weights(40, 30, 30)

        self.assertEqual(weights, (0.4, 0.3, 0.3))

    def test_normalize_weights_rejects_zero_total(self):
        with self.assertRaises(ValueError):
            query_service.normalize_weights(0, 0, 0)

    def test_build_grid_filters_collects_optional_params(self):
        where_parts, params = query_service.build_grid_filters(
            layer_name="detail",
            bbox="1,2,3,4",
            county="Vilniaus apskritis",
            min_score=0.2,
            max_score=0.9,
            w_restr=0.4,
            w_soil=0.3,
            w_road=0.3,
        )

        self.assertIn("layer = :layer", where_parts)
        self.assertIn("county = :county", where_parts)
        self.assertTrue(any("geometry && ST_MakeEnvelope" in part for part in where_parts))
        self.assertTrue(any(":min_score" in part for part in where_parts))
        self.assertTrue(any(":max_score" in part for part in where_parts))
        self.assertEqual(params["county"], "Vilniaus apskritis")
        self.assertEqual(params["minx"], 1.0)
        self.assertEqual(params["maxy"], 4.0)

    def test_build_grid_query_adds_limit_only_when_requested(self):
        sql_without_limit = query_service.build_grid_query(["layer = :layer"], limit=None)
        sql_with_limit = query_service.build_grid_query(["layer = :layer"], limit=25)

        self.assertNotIn("LIMIT :limit", sql_without_limit)
        self.assertIn("LIMIT :limit", sql_with_limit)

    def test_grid_query_keeps_the_response_structure(self):
        sql = query_service.build_grid_query(["layer = :layer"], limit=None)

        self.assertEqual(
            re.findall(r"'(\w+)', ", sql.split("'properties', json_build_object(")[1]),
            [
                "layer",
                "forest_pct",
                "tex_score",
                "dra_score",
                "ph_score",
                "reljef_score",
                "akmen_score",
                "soil_index_raw",
                "restrictions_index",
                "soil_index",
                "road_score",
                "forest_type",
                "municipality",
                "county",
                "final_score",
                "class",
                "weights",
                "restrictions",
                "soil",
                "road",
                "geometry",
            ],
        )
        self.assertIn('{"type":"FeatureCollection","features":[', sql)
        self.assertIn("string_agg(", sql)

    def test_compact_grid_query_has_only_the_properties_of_the_map(self):
        sql = query_service.build_grid_query(["layer = :layer"], limit=None, compact=True)

        self.assertEqual(
            re.findall(r"'(\w+)', ", sql.split("'properties', json_build_object(")[1]),
            [
                "layer",
                "forest_pct",
                "restrictions_index",
                "soil_index",
                "road_score",
                "forest_type",
                "municipality",
                "county",
                "final_score",
                "geometry",
            ],
        )
        self.assertIn("round((COALESCE(cells.forest_pct, 0))::numeric, 6)", sql)
        self.assertNotIn("round((COALESCE(cells.final_score", sql)

    def test_missing_county_is_derived_from_the_municipality(self):
        county_map = query_service.build_county_map_sql()

        self.assertEqual(county_map.count("('"), 60)
        self.assertIn("('Raseinių r. sav.', 'Kauno apskritis')", county_map)
        self.assertIn(
            "COALESCE(NULLIF(cells.county, ''), county_map.county)",
            query_service.build_grid_query([], limit=None),
        )

    def test_serialize_stats_rounds_and_omits_bounds_of_an_empty_result(self):
        row = SimpleNamespace(
            _mapping={
                "count": 3,
                "green": 1,
                "yellow": 1,
                "red": 1,
                "avg_score": 0.50004,
                "min_score": 0.1,
                "max_score": 0.90006,
            }
        )
        empty_row = SimpleNamespace(
            _mapping={
                "count": 0,
                "green": 0,
                "yellow": 0,
                "red": 0,
                "avg_score": None,
                "min_score": None,
                "max_score": None,
            }
        )

        self.assertEqual(
            query_service.serialize_stats(row),
            {
                "count": 3,
                "green": 1,
                "yellow": 1,
                "red": 1,
                "avg_score": 0.5,
                "min_score": 0.1,
                "max_score": 0.9001,
            },
        )
        self.assertEqual(
            query_service.serialize_stats(empty_row),
            {"count": 0, "green": 0, "yellow": 0, "red": 0, "avg_score": 0.0},
        )


if __name__ == "__main__":
    unittest.main()
