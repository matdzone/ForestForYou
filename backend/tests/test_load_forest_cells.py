import tempfile
import unittest
from pathlib import Path

from scripts import load_forest_cells as loader

DUMP = """--
-- PostgreSQL database dump
--

SET statement_timeout = 0;
SELECT pg_catalog.set_config('search_path', '', false);

CREATE TABLE public.forest_cells (
    id integer NOT NULL,
    layer text NOT NULL
);

CREATE SEQUENCE public.forest_cells_id_seq
    AS integer
    START WITH 1;

ALTER SEQUENCE public.forest_cells_id_seq OWNED BY public.forest_cells.id;

CREATE TABLE public.users (
    id integer NOT NULL,
    email character varying NOT NULL
);

INSERT INTO public.forest_cells (id, layer) VALUES (1, 'coarse');
INSERT INTO public.forest_cells (id, layer) VALUES (2, 'detail');
INSERT INTO public.users (id, email) VALUES (1, 'someone@example.com');

SELECT pg_catalog.setval('public.forest_cells_id_seq', 2, true);
SELECT pg_catalog.setval('public.users_id_seq', 1, true);

ALTER TABLE ONLY public.forest_cells
    ADD CONSTRAINT forest_cells_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);

CREATE INDEX idx_forest_cells_layer ON public.forest_cells USING btree (layer);
"""


class LoadForestCellsTests(unittest.TestCase):
    def statements(self, dump=DUMP):
        return list(loader.forest_cells_statements(dump.splitlines(keepends=True)))

    def test_only_forest_cells_statements_are_kept(self):
        statements = self.statements()

        self.assertEqual(
            [loader.statement_kind(statement) for statement in statements],
            [
                "CREATE TABLE",
                "CREATE SEQUENCE",
                "ALTER SEQUENCE",
                "INSERT INTO",
                "INSERT INTO",
                "SELECT pg_catalog.setval('public.forest_cells_id_seq',",
                "ALTER TABLE",
                "CREATE INDEX",
            ],
        )
        self.assertFalse(any("users" in statement for statement in statements))
        self.assertFalse(any(statement.startswith("SET") for statement in statements))

    def test_multi_line_statements_are_kept_whole(self):
        create_table, *_, constraint, _ = self.statements()

        self.assertTrue(create_table.startswith("CREATE TABLE public.forest_cells ("))
        self.assertTrue(create_table.endswith(");"))
        self.assertIn("ADD CONSTRAINT forest_cells_pkey", constraint)

    def test_copy_dumps_and_cut_files_are_rejected(self):
        with self.assertRaises(ValueError):
            self.statements("COPY public.forest_cells (id) FROM stdin;\n1\n\\.\n")
        with self.assertRaises(ValueError):
            self.statements("INSERT INTO public.forest_cells VALUES (1,\n")

    def test_statements_are_sent_in_batches(self):
        self.assertEqual(
            [len(batch) for batch in loader.batches(range(5), 2)],
            [2, 2, 1],
        )

    def test_missing_dump_stops_the_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SystemExit):
                loader.main([str(Path(tmp) / "missing.sql")])

    def test_missing_counties_are_filled_for_every_known_municipality(self):
        class Cursor:
            def executemany(self, sql, params):
                self.sql, self.params = sql, params

        cursor = Cursor()
        loader.fill_missing_counties(cursor)

        self.assertIn("county IS NULL", cursor.sql)
        self.assertEqual(len(cursor.params), 60)
        self.assertIn(
            {"municipality": "Raseinių r. sav.", "county": "Kauno apskritis"}, cursor.params
        )

    def test_default_dump_is_in_the_ignored_data_folder(self):
        self.assertEqual(loader.DEFAULT_DUMP.parent.name, "data")
        self.assertEqual(loader.DEFAULT_DUMP.name, "forestdb.sql")


if __name__ == "__main__":
    unittest.main()
