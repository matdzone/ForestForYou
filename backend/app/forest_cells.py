"""Attributes of a grid cell that the pipeline writes, PostGIS stores and the map API returns."""

NUMERIC_COLUMNS = (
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
)

TEXT_COLUMNS = (
    "forest_type",
    "municipality",
    "county",
)

CELL_COLUMNS = NUMERIC_COLUMNS + TEXT_COLUMNS

# Cells with a smaller forest share are neither stored nor shown.
MIN_FOREST_PCT = 0.2
