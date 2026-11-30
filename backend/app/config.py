import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT_DIR = Path(__file__).resolve().parents[2]

DATA_DIR = ROOT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"

# Cache directories
CACHE_COARSE_DIR = PROCESSED_DIR / "coarse"
CACHE_DETAIL_DIR = PROCESSED_DIR / "detail"

COARSE_TILES_DIR = CACHE_COARSE_DIR / "tiles"
DETAIL_TILES_DIR = CACHE_DETAIL_DIR / "tiles"

# Source datasets
GDB_VMT = RAW_DIR / "VMT_DB" / "vmt_db.gdb"
GDB_NATURA = RAW_DIR / "VSTT-NATURA-miskai" / "Natura2000_misku_ribojimai.gdb"
GDB_DIRV = RAW_DIR / "Dirv_DR10LT" / "Dirv_DR10LT" / "DIRV_DB10LT.gdb"
SHP_ROADS = RAW_DIR / "ValstybiniuKeliuTinklas_2025" / "ValstybiniuKeliuTinklas_2025.shp"
GDB_CLC = RAW_DIR / "Misku_tipai" / "CLC_CHA.gdb"
GDB_STATS = RAW_DIR / "Bendroji_statistika" / "Bendroji_statistika.gdb"

# Source layers
LAYER_AREA = "Valstybines_reiksmes_misku_plotu_ribos"
LAYER_FOREST = "Misku_pogrupiai"
LAYER_DIRV = os.getenv("LAYER_DIRV", "konturas")
LAYER_DIRV_PROFILE = os.getenv("LAYER_DIRV_PROFILE", "profilis")
LAYER_CLC = os.getenv("LAYER_CLC", "U2018_CLC2018_V2020_20u1")
LAYER_MUNICIPALITY_2022 = os.getenv("LAYER_MUNICIPALITY_2022", "SAV_gyventoju_statistika_2022")

# CRS and defaults
CRS_METRIC = "EPSG:3346"

DEFAULT_COARSE_GRID_SIZE_M = int(os.getenv("DEFAULT_COARSE_GRID_SIZE_M", "1500"))
DEFAULT_COARSE_TILE_SIZE_M = int(os.getenv("DEFAULT_COARSE_TILE_SIZE_M", "15000"))

# The tile size has to be a multiple of the grid size, otherwise cells of different tiles overlap.
DEFAULT_DETAIL_GRID_SIZE_M = int(os.getenv("DEFAULT_DETAIL_GRID_SIZE_M", "300"))
DEFAULT_DETAIL_TILE_SIZE_M = int(os.getenv("DEFAULT_DETAIL_TILE_SIZE_M", "6000"))

DEFAULT_SIMPLIFY_TOL_M = float(os.getenv("DEFAULT_SIMPLIFY_TOL_M", "5"))
MAX_WORKERS = int(os.getenv("MAX_WORKERS", str(max(1, (os.cpu_count() or 4) - 1))))

# Lithuania boundary in EPSG:3346 (rough bounding box as polygon)
LT_BOUNDARY_WKT = (
    "POLYGON((200000 5960000, 700000 5960000, 700000 6260000, 200000 6260000, 200000 5960000))"
)

# Authentication
SECRET_KEY = os.getenv("SECRET_KEY", "your-super-secret-key-change-this")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "480"))

# Database and external services
DATABASE_URL = os.getenv("DATABASE_URL")
FRONTEND_URL = os.getenv("FRONTEND_URL", "https://forestforyou.eu")
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY")
BREVO_API_KEY = os.getenv("BREVO_API_KEY")
MAIL_FROM = os.getenv("MAIL_FROM", "no-reply@forestforyou.eu")
MAIL_FROM_NAME = os.getenv("MAIL_FROM_NAME", "ForestForYou")


def get_cache_dir(layer_name: str) -> Path:
    if layer_name == "detail":
        return CACHE_DETAIL_DIR
    return CACHE_COARSE_DIR


def get_tiles_dir(layer_name: str) -> Path:
    if layer_name == "detail":
        return DETAIL_TILES_DIR
    return COARSE_TILES_DIR


def get_tile_index_path(layer_name: str) -> Path:
    return get_cache_dir(layer_name) / "tile_index.parquet"


def get_tile_index_geojson_path(layer_name: str) -> Path:
    return get_cache_dir(layer_name) / "tile_index.geojson"


def get_status_path(layer_name: str) -> Path:
    return get_cache_dir(layer_name) / "status.json"


def get_metadata_path(layer_name: str) -> Path:
    return get_cache_dir(layer_name) / "metadata.json"


def ensure_cache_dirs(layer_name: str) -> None:
    get_tiles_dir(layer_name).mkdir(parents=True, exist_ok=True)
