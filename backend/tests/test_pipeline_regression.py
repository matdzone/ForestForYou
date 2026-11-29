"""Vectorised overlap calculations must match a plain cell-by-cell implementation."""

import unittest

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import LineString, Point, box

from app.services.pipeline import attributes, geometry, indexes, soil
from app.services.scoring import FINAL_SCORE_SQL, final_score, normalize_weights

CRS = "EPSG:3346"


def random_layer(rng, count, **columns):
    geoms = []
    for _ in range(count):
        x, y = rng.uniform(-20, 110, 2)
        width, height = rng.uniform(1, 40, 2)
        geoms.append(box(x, y, x + width, y + height))
    return gpd.GeoDataFrame(columns, geometry=geoms, crs=CRS)


class PipelineRegressionTests(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(1)
        self.grid = geometry.build_grid_for_bounds((0, 0, 100, 100), 10)
        self.grid["cell_local_id"] = range(len(self.grid))

    def test_coverage_matches_cell_by_cell_result(self):
        layer = random_layer(self.rng, 12)
        layer.loc[len(layer)] = [None]

        result = geometry.cover_pct_by_sindex(self.grid, layer, "covered")

        expected = [
            min(1.0, sum(cell.intersection(geom).area for geom in layer.geometry if geom) / 100)
            for cell in self.grid.geometry
        ]
        np.testing.assert_allclose(result["covered"], expected, atol=1e-12)

    def test_weighted_texture_matches_cell_by_cell_result(self):
        layer = random_layer(self.rng, 8, tex_score=self.rng.uniform(0, 100, 8))

        result = soil.soil_weighted_texture(self.grid, layer)

        expected = []
        for cell in self.grid.geometry:
            areas = np.array([cell.intersection(geom).area for geom in layer.geometry])
            total = areas.sum()
            expected.append((areas * layer["tex_score"]).sum() / total if total else 0.0)
        np.testing.assert_allclose(result["tex_score"], expected, atol=1e-9)
        self.assertIn(0.0, expected)

    def test_dominant_values_match_cell_by_cell_result(self):
        codes = ["311", "312", "313", "211"]
        layer = random_layer(self.rng, 10, Code_18=[codes[i % 4] for i in range(10)])

        result = attributes.assign_dominant_forest_type(self.grid, layer)

        for cell, actual in zip(self.grid.geometry, result["forest_type"], strict=True):
            areas = {}
            for code, geom in zip(layer["Code_18"], layer.geometry, strict=True):
                name = attributes.FOREST_TYPE_BY_CLC_CODE.get(code)
                area = cell.intersection(geom).area
                if name and area > 0:
                    areas[name] = areas.get(name, 0) + area
            if areas:
                self.assertAlmostEqual(areas[actual], max(areas.values()))
            else:
                self.assertTrue(pd.isna(actual))

    def test_road_score_matches_distance_to_all_roads(self):
        roads = gpd.GeoDataFrame(
            geometry=[LineString([(0, 0), (50, 20)]), LineString([(500, 0), (500, 900)])],
            crs=CRS,
        )

        result = indexes.calculate_road_score(self.grid, roads)

        union = roads.union_all()
        expected = [1 / (1 + cell.distance(union) / 1500) for cell in self.grid.geometry]
        np.testing.assert_allclose(result, expected, atol=1e-12)

    def test_roads_outside_the_search_distance_do_not_change_the_score(self):
        raw_score = 1 / (1 + indexes.ROAD_SEARCH_DISTANCE_M / indexes.ROAD_HALF_SCORE_DISTANCE_M)

        self.assertLess(indexes.sharpen(raw_score, indexes.ROAD_SHARPNESS), 1e-8)

    def test_grid_is_ordered_by_x_and_then_by_y(self):
        grid = geometry.build_grid_for_bounds((0, 0, 20, 20), 10)

        self.assertEqual(
            [geom.bounds[:2] for geom in grid.geometry],
            [(0, 0), (0, 10), (10, 0), (10, 10)],
        )

    def test_neighbouring_tiles_do_not_overlap(self):
        tile_size = geometry.align_tile_size(300, 5000)
        left = geometry.build_grid_for_bounds((0, 0, tile_size, tile_size), 300)

        self.assertEqual(tile_size, 5100)
        self.assertEqual(left.total_bounds[2], tile_size)

    def test_tiles_are_limited_by_bounds(self):
        area = gpd.GeoDataFrame(geometry=[box(1, 1, 99, 99), Point(250, 250)], crs=CRS)

        self.assertEqual(len(geometry.build_tiles(area, 50)), 5)
        self.assertEqual(
            geometry.build_tiles(area, 50, (10, 10, 20, 20)),
            [(0.0, 0.0, 50.0, 50.0)],
        )

    def test_python_score_matches_the_sql_formula(self):
        restrictions, soil_index, road = self.rng.random((3, 200))
        weights = normalize_weights(50, 20, 10)
        # Evaluate the SQL text itself so that the two definitions cannot drift apart.
        expression = (
            FINAL_SCORE_SQL.replace("POWER(", "np.power(")
            .replace("COALESCE(restrictions_index, 0)", "restrictions")
            .replace("COALESCE(soil_index, 0)", "soil_index")
            .replace("COALESCE(road_score, 0)", "road")
            .replace(":w_restr", "weights[0]")
            .replace(":w_soil", "weights[1]")
            .replace(":w_road", "weights[2]")
            .replace("CASE", "np.where(")
            .replace("WHEN", "")
            .replace("THEN", ",")
            .replace("ELSE", ",")
            .replace("END", ")")
        )
        expected = eval(  # noqa: S307 - the expression is a constant of the application
            " ".join(expression.split()),
            {
                "np": np,
                "restrictions": restrictions,
                "soil_index": soil_index,
                "road": road,
                "weights": weights,
            },
        )

        np.testing.assert_allclose(
            final_score(restrictions, soil_index, road, weights), expected, rtol=1e-12
        )


if __name__ == "__main__":
    unittest.main()
