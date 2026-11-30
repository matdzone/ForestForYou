import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import geopandas as gpd
from shapely.geometry import Point, box

from app.config import CRS_METRIC
from app.services.pipeline import (
    attributes,
    geometry,
    indexes,
    readers,
    runner,
    soil,
    status,
    tiles,
)


class PipelineMoreTests(unittest.TestCase):
    def test_status_and_metadata_helpers_use_configured_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            status_path = base / "status.json"
            metadata_path = base / "metadata.json"

            with patch.object(status, "get_status_path", return_value=status_path):
                self.assertEqual(
                    status.read_status("coarse"),
                    {"layer": "coarse", "status": "idle", "message": "No analysis yet."},
                )
                status.write_status("coarse", "running", "Working", {"x": 1})
                self.assertEqual(status.read_status("coarse")["x"], 1)

            with patch.object(status, "get_metadata_path", return_value=metadata_path):
                self.assertEqual(
                    status.get_metadata("coarse"),
                    {"ok": False, "layer": "coarse", "message": "No metadata yet."},
                )
                metadata_path.write_text(json.dumps({"ok": True}), encoding="utf-8")
                self.assertEqual(status.get_metadata("coarse"), {"ok": True})

    def test_clear_analysis_cache_removes_index_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            paths = [base / "index.parquet", base / "index.geojson", base / "metadata.json"]
            for path in paths:
                path.write_text("x", encoding="utf-8")

            with (
                patch.object(runner, "clear_old_tiles") as mocked_clear,
                patch.object(
                    runner,
                    "get_tile_index_path",
                    return_value=paths[0],
                ),
                patch.object(runner, "get_tile_index_geojson_path", return_value=paths[1]),
                patch.object(
                    runner,
                    "get_metadata_path",
                    return_value=paths[2],
                ),
            ):
                runner.clear_analysis_cache("coarse")

            mocked_clear.assert_called_once_with("coarse")
            self.assertTrue(all(not path.exists() for path in paths))

    def test_read_vector_returns_empty_when_file_missing(self):
        result = readers.read_vector(Path("missing.shp"))

        self.assertTrue(result.empty)
        self.assertEqual(str(result.crs), CRS_METRIC)

    def test_prepare_layer_and_layers_delegate_to_geometry_helpers(self):
        gdf = gpd.GeoDataFrame(geometry=[box(0, 0, 1, 1)], crs=CRS_METRIC)

        with (
            patch.object(geometry, "simplify_geoms", return_value=gdf) as mocked_simplify,
            patch.object(
                geometry,
                "fix_invalid",
                return_value=gdf,
            ) as mocked_fix,
        ):
            self.assertIs(geometry.prepare_layer(gdf, 5), gdf)
            prepared = geometry.prepare_layers({"a": gdf}, 5)

        self.assertEqual(prepared, {"a": gdf})
        self.assertEqual(mocked_simplify.call_count, 2)
        self.assertEqual(mocked_fix.call_count, 2)

    def test_calculate_road_score_scores_near_road_higher_than_far_cell(self):
        grid = gpd.GeoDataFrame(
            geometry=[box(0, 0, 10, 10), box(3000, 0, 3010, 10)],
            crs=CRS_METRIC,
        )
        roads = gpd.GeoDataFrame(geometry=[Point(0, 0)], crs=CRS_METRIC)

        scores = indexes.calculate_road_score(grid, roads)

        self.assertGreater(scores.iloc[0], scores.iloc[1])
        self.assertGreater(scores.iloc[0], 0)

    def test_cover_pct_by_sindex_calculates_intersection_share(self):
        grid = gpd.GeoDataFrame(geometry=[box(0, 0, 10, 10)], crs=CRS_METRIC)
        layer = gpd.GeoDataFrame(geometry=[box(0, 0, 5, 10)], crs=CRS_METRIC)

        result = geometry.cover_pct_by_sindex(grid, layer, "covered")

        self.assertAlmostEqual(result.loc[0, "covered"], 0.5)

    def test_soil_weighted_texture_uses_intersection_area_weights(self):
        grid = gpd.GeoDataFrame(geometry=[box(0, 0, 10, 10)], crs=CRS_METRIC)
        soil_layer = gpd.GeoDataFrame(
            {"tex_score": [100.0, 0.0]},
            geometry=[box(0, 0, 5, 10), box(5, 0, 10, 10)],
            crs=CRS_METRIC,
        )

        result = soil.soil_weighted_texture(grid, soil_layer)

        self.assertAlmostEqual(result.loc[0, "tex_score"], 50.0)

    def test_simplify_geoms_and_fix_invalid_keep_valid_non_empty_geometries(self):
        gdf = gpd.GeoDataFrame(geometry=[box(0, 0, 1, 1), None], crs=CRS_METRIC)

        simplified = geometry.simplify_geoms(gdf, 0)
        fixed = geometry.fix_invalid(gdf)

        self.assertIs(simplified, gdf)
        self.assertEqual(len(fixed), 1)

    def test_aggregate_profile_scores_maps_point_scores_to_grid_cell(self):
        grid = gpd.GeoDataFrame(
            {"cell_local_id": [1]},
            geometry=[box(0, 0, 10, 10)],
            crs=CRS_METRIC,
        )
        profile = gpd.GeoDataFrame(
            {"dra_score": [80], "ph_score": [70], "reljef_score": [60], "akmen_score": [50]},
            geometry=[Point(5, 5)],
            crs=CRS_METRIC,
        )

        result = soil.aggregate_profile_scores(grid, profile)

        self.assertEqual(result.loc[0, "dra_score"], 80)
        self.assertEqual(result.loc[0, "akmen_score"], 50)

    def test_build_soil_index_adds_missing_columns_and_clips(self):
        grid = gpd.GeoDataFrame({"tex_score": [200.0]}, geometry=[box(0, 0, 1, 1)], crs=CRS_METRIC)

        result = soil.build_soil_index(grid)

        self.assertEqual(result.loc[0, "soil_index_raw"], 80.0)
        self.assertEqual(result.loc[0, "soil_index"], 0.8)
        self.assertIn("ph_score", result.columns)

    def test_assign_admin_areas_sets_dominant_municipality_and_county(self):
        grid = gpd.GeoDataFrame(geometry=[box(0, 0, 10, 10)], crs=CRS_METRIC)
        admin = gpd.GeoDataFrame(
            {"Savivaldybe": ["Vilniaus m. sav."]},
            geometry=[box(0, 0, 10, 10)],
            crs=CRS_METRIC,
        )

        result = attributes.assign_admin_areas(grid, admin)

        self.assertEqual(result.loc[0, "municipality"], "Vilniaus m. sav.")
        self.assertEqual(result.loc[0, "county"], "Vilniaus apskritis")

    def test_assign_admin_areas_maps_raseiniai_to_kaunas_county(self):
        grid = gpd.GeoDataFrame(geometry=[box(0, 0, 10, 10)], crs=CRS_METRIC)
        admin = gpd.GeoDataFrame(
            {"Savivaldybe": ["Raseinių r. sav."]},
            geometry=[box(0, 0, 10, 10)],
            crs=CRS_METRIC,
        )

        result = attributes.assign_admin_areas(grid, admin)

        self.assertEqual(result.loc[0, "municipality"], "Raseinių r. sav.")
        self.assertEqual(result.loc[0, "county"], "Kauno apskritis")

    def test_assign_dominant_forest_type_uses_largest_intersection(self):
        grid = gpd.GeoDataFrame(geometry=[box(0, 0, 10, 10)], crs=CRS_METRIC)
        clc = gpd.GeoDataFrame(
            {"Code_18": ["311", "312"]},
            geometry=[box(0, 0, 7, 10), box(7, 0, 10, 10)],
            crs=CRS_METRIC,
        )

        result = attributes.assign_dominant_forest_type(grid, clc)

        self.assertEqual(result.loc[0, "forest_type"], "Lapuočių miškai")

    def test_tile_and_grid_builders_create_expected_shapes(self):
        self.assertEqual(tiles.tile_filename((0, 1, 2, 3)), "tile_0_1_2_3")
        grid = geometry.build_grid_for_bounds((0, 0, 2, 2), 1)
        tile_bounds = geometry.build_tiles(
            gpd.GeoDataFrame(geometry=[box(0, 0, 2, 2)], crs=CRS_METRIC), 1
        )

        self.assertEqual(len(grid), 4)
        self.assertEqual(len(tile_bounds), 4)

    def test_write_gdf_with_fallback_uses_geojson_when_parquet_fails(self):
        gdf = gpd.GeoDataFrame(geometry=[box(0, 0, 1, 1)], crs=CRS_METRIC)
        with tempfile.TemporaryDirectory() as tmp:
            out_base = Path(tmp) / "tile"
            with (
                patch.object(gdf, "to_parquet", side_effect=RuntimeError("no parquet")),
                patch.object(
                    gdf,
                    "to_file",
                ) as mocked_file,
            ):
                actual = tiles.write_gdf_with_fallback(gdf, out_base)

        self.assertTrue(actual.endswith(".geojson"))
        mocked_file.assert_called_once()

    def test_combine_natura_layers_dissolves_non_empty_inputs(self):
        empty = gpd.GeoDataFrame(geometry=[], crs=CRS_METRIC)
        layer = gpd.GeoDataFrame(geometry=[box(0, 0, 1, 1)], crs=CRS_METRIC)

        combined = indexes.combine_natura_layers(empty, layer)

        self.assertEqual(len(combined), 1)

    def test_forest_group_coverages_create_all_columns(self):
        grid = gpd.GeoDataFrame(geometry=[box(0, 0, 10, 10)], crs=CRS_METRIC)
        forest = gpd.GeoDataFrame(
            {"grupe": [1, 4]},
            geometry=[box(0, 0, 5, 10), box(5, 0, 10, 10)],
            crs=CRS_METRIC,
        )

        covered = indexes.apply_forest_group_coverages(grid, forest)
        without_forest = indexes.apply_forest_group_coverages(
            grid, gpd.GeoDataFrame(geometry=[], crs=CRS_METRIC)
        )

        self.assertAlmostEqual(covered.loc[0, "grp1_pct"], 0.5)
        self.assertAlmostEqual(covered.loc[0, "grp4_pct"], 0.5)
        self.assertEqual(covered.loc[0, "grp2_pct"], 0.0)
        self.assertEqual(without_forest.loc[0, "grp1_pct"], 0.0)

    def test_index_and_payload_helpers_calculate_expected_fields(self):
        grid = gpd.GeoDataFrame(
            {
                "n2000_index": [1.0],
                "vmt_index": [1.0],
                "soil_index": [1.0],
                "road_score": [1.0],
                "cell_local_id": [7],
                "forest_pct": [0.8],
                "tex_score": [50],
                "dra_score": [60],
                "ph_score": [70],
                "reljef_score": [80],
                "akmen_score": [90],
                "soil_index_raw": [75],
                "forest_type": ["A"],
                "municipality": ["B"],
                "county": ["C"],
            },
            geometry=[box(0, 0, 1, 1)],
            crs=CRS_METRIC,
        )

        restricted = indexes.calculate_restrictions_index(grid)
        preview = indexes.calculate_preview_final_score(restricted)
        payload = tiles.build_tile_payload(preview, 1, 2)
        result = tiles.build_tile_result(preview, "tile.parquet", (1, 2, 3, 4))

        self.assertEqual(restricted.loc[0, "restrictions_index"], 1.0)
        self.assertEqual(preview.loc[0, "final_score"], 1.0)
        self.assertEqual(payload.loc[0, "tile_xmin"], 1)
        self.assertEqual(result["green_count"], 1)
        self.assertEqual(result["n_cells"], 1)

    def test_clear_old_tiles_removes_files_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            tiles_dir = Path(tmp)
            file_path = tiles_dir / "tile.parquet"
            nested_dir = tiles_dir / "nested"
            file_path.write_text("x", encoding="utf-8")
            nested_dir.mkdir()

            with patch.object(runner, "get_tiles_dir", return_value=tiles_dir):
                runner.clear_old_tiles("coarse")

            self.assertFalse(file_path.exists())
            self.assertTrue(nested_dir.exists())


if __name__ == "__main__":
    unittest.main()
