import tempfile
import unittest
from pathlib import Path

import geopandas as gpd
from shapely.geometry import box

from app.config import CRS_METRIC
from app.services.admin_areas import COUNTY_BY_MUNICIPALITY, canonical_municipality_name
from scripts import enrich_forest_cells as enrich


def cells(*bounds):
    return gpd.GeoDataFrame(
        {"id": list(range(1, len(bounds) + 1))},
        geometry=[box(*b) for b in bounds],
        crs=CRS_METRIC,
    )


class MunicipalityNameTests(unittest.TestCase):
    def test_registry_spellings_match_the_application_names(self):
        for name, expected in (
            ("Alytaus miesto", "Alytaus m. sav."),
            ("Alytaus rajono savivaldybė", "Alytaus r. sav."),
            ("Birštono", "Birštono sav."),
            ("Kazlų Rūdos savivaldybė", "Kazlų Rūdos sav."),
            ("  VILNIAUS MIESTO SAV.  ", "Vilniaus m. sav."),
            ('"Kauno r. sav."', "Kauno r. sav."),
            ("Siauliu miesto", "Šiaulių m. sav."),
        ):
            with self.subTest(name=name):
                self.assertEqual(canonical_municipality_name(name), expected)

    def test_every_application_name_matches_itself(self):
        for name in COUNTY_BY_MUNICIPALITY:
            self.assertEqual(canonical_municipality_name(name), name)

    def test_ambiguous_and_unknown_names_are_not_guessed(self):
        self.assertIsNone(canonical_municipality_name("Alytaus"))
        self.assertIsNone(canonical_municipality_name("Nežinoma"))
        self.assertIsNone(canonical_municipality_name(""))
        self.assertIsNone(canonical_municipality_name(None))


class EnrichCellsTests(unittest.TestCase):
    def test_municipalities_are_renamed_and_unknown_names_reported(self):
        source = gpd.GeoDataFrame(
            {"pavadinimas": ["Kauno rajono", "Atlantida"]},
            geometry=[box(0, 0, 10, 10), box(10, 0, 20, 10)],
        )

        prepared, unknown = enrich.prepare_municipalities(source)

        self.assertEqual(prepared["Savivaldybe"].tolist(), ["Kauno r. sav."])
        self.assertEqual(str(prepared.crs), CRS_METRIC)
        self.assertEqual(unknown, ["Atlantida"])

    def test_missing_name_field_stops_the_script(self):
        source = gpd.GeoDataFrame({"kodas": [1]}, geometry=[box(0, 0, 1, 1)])

        with self.assertRaises(SystemExit):
            enrich.prepare_municipalities(source)
        with self.assertRaises(SystemExit):
            enrich.prepare_municipalities(source, "nera")

    def test_cells_get_the_dominant_municipality_county_and_forest_type(self):
        municipalities, _ = enrich.prepare_municipalities(
            gpd.GeoDataFrame(
                {"Savivaldybe": ["Raseinių r. sav.", "Kelmės r. sav."]},
                geometry=[box(0, 0, 7, 10), box(7, 0, 20, 10)],
                crs=CRS_METRIC,
            )
        )
        clc = gpd.GeoDataFrame(
            {"Code_18": ["312", "211"]},
            geometry=[box(0, 0, 10, 10), box(10, 0, 20, 10)],
            crs=CRS_METRIC,
        )

        result = enrich.enrich_cells(
            cells((0, 0, 10, 10), (10, 0, 20, 10), (50, 50, 60, 60)), municipalities, clc
        )

        self.assertEqual(
            result.to_dict("records"),
            [
                {
                    "id": 1,
                    "municipality": "Raseinių r. sav.",
                    "county": "Kauno apskritis",
                    "forest_type": "Spygliuočių miškai",
                },
                {
                    "id": 2,
                    "municipality": "Kelmės r. sav.",
                    "county": "Šiaulių apskritis",
                    "forest_type": None,
                },
                {"id": 3, "municipality": None, "county": None, "forest_type": None},
            ],
        )

    def test_only_requested_attributes_are_returned(self):
        result = enrich.enrich_cells(cells((0, 0, 1, 1)))

        self.assertEqual(list(result.columns), ["id"])

    def test_corine_is_read_around_the_cells_in_its_own_crs(self):
        corine = gpd.GeoDataFrame(
            {"Code_18": ["311", "313"]},
            geometry=[box(500000, 6100000, 501000, 6101000), box(600000, 6100000, 601000, 6101000)],
            crs=CRS_METRIC,
        ).to_crs("EPSG:3035")

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "clc.gpkg"
            corine.to_file(path, layer="clc", engine="pyogrio")
            result = enrich.read_clc(path, "clc", (500100, 6100100, 500200, 6100200))

        self.assertEqual(result["Code_18"].tolist(), ["311"])
        self.assertEqual(str(result.crs), CRS_METRIC)

    def test_arguments_require_a_source(self):
        with self.assertRaises(SystemExit):
            enrich.parse_args([])

        args = enrich.parse_args(["--clc", "clc.gdb", "--layer", "detail", "--dry-run"])
        self.assertEqual((args.layer, args.dry_run, args.municipalities), ("detail", True, None))


if __name__ == "__main__":
    unittest.main()
