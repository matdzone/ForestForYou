import unittest

from app.services.admin_areas import county_for_municipality, normalize_municipality_name


class AdminAreasTests(unittest.TestCase):
    def test_normalize_municipality_name_strips_quotes_whitespace_and_empty_values(self):
        self.assertEqual(
            normalize_municipality_name('  "Kauno   r.   sav."  '),
            "Kauno r. sav.",
        )
        self.assertIsNone(normalize_municipality_name("   "))
        self.assertIsNone(normalize_municipality_name(None))

    def test_county_for_municipality_maps_known_values_and_rejects_unknowns(self):
        self.assertEqual(county_for_municipality("Kauno r. sav."), "Kauno apskritis")
        self.assertEqual(county_for_municipality('  "Kauno   r.   sav."  '), "Kauno apskritis")
        self.assertIsNone(county_for_municipality("Nezinoma sav."))
        self.assertIsNone(county_for_municipality(None))


if __name__ == "__main__":
    unittest.main()
