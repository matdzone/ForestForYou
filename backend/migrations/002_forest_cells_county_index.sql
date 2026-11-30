-- Žemėlapio užklausos filtruojamos pagal apskritį.
-- Naujai importuojant duomenis (scripts/import_to_postgis.py) indeksas sukuriamas automatiškai.
CREATE INDEX IF NOT EXISTS idx_forest_cells_county ON forest_cells (county);
