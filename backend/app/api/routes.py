from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from ..config import DEFAULT_SIMPLIFY_TOL_M, MAX_WORKERS
from ..database import get_db
from ..models import User
from ..schemas_auth import (
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
)
from ..services.auth_service import (
    build_login_response,
    create_password_reset_token,
    login_user,
    register_user,
    reset_user_password,
)
from ..services.pipeline import get_metadata, process_analysis, read_status
from ..services.query_service import (
    get_counties,
    query_distribution,
    query_grid,
    query_stats,
)
from ..services.scoring import (
    DEFAULT_RESTRICTIONS_WEIGHT,
    DEFAULT_ROAD_WEIGHT,
    DEFAULT_SOIL_WEIGHT,
)
from .dependencies import get_current_user
from .errors import http_errors

LAYER_PATTERN = "^(coarse|detail)$"
BBOX_DESCRIPTION = "EPSG:3346 bbox: minx,miny,maxx,maxy"

router = APIRouter()


@router.post("/register")
def register(user_data: RegisterRequest, db: Session = Depends(get_db)):
    return register_user(db, user_data)


@router.post("/login")
def login(user_data: LoginRequest, db: Session = Depends(get_db)):
    return login_user(db, user_data)


@router.post("/refresh-token")
def refresh_token(current_user: User = Depends(get_current_user)):
    return build_login_response(current_user)


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(request: ForgotPasswordRequest, db: Session = Depends(get_db)):
    return create_password_reset_token(db, request)


@router.post("/reset-password")
def reset_password(request: ResetPasswordRequest, db: Session = Depends(get_db)):
    return reset_user_password(db, request)


@router.get("/protected")
def protected_route(current_user: User = Depends(get_current_user)):
    display_name = " ".join(
        part for part in [current_user.first_name, current_user.last_name] if part
    ).strip()
    return {"message": f"Hello {display_name}, you are authenticated!"}


@router.get("/health")
def health_check():
    return {"status": "healthy", "database": "postgresql"}


@router.get("/status")
def status(layer: str = Query(default="coarse", pattern=LAYER_PATTERN)):
    with http_errors(400):
        return read_status(layer)


@router.get("/metadata")
def metadata(layer: str = Query(default="coarse", pattern=LAYER_PATTERN)):
    with http_errors(400):
        return get_metadata(layer)


@router.post("/analyze")
def analyze(
    layer: str = Query(default="coarse", pattern=LAYER_PATTERN),
    grid_size: int | None = None,
    tile_size: int | None = None,
    simplify_tol_m: float = DEFAULT_SIMPLIFY_TOL_M,
    max_workers: int = MAX_WORKERS,
    clear_cache: bool = True,
    bbox: str | None = Query(default=None, description=BBOX_DESCRIPTION),
):
    with http_errors(500):
        return process_analysis(
            layer_name=layer,
            grid_size=grid_size,
            tile_size=tile_size,
            simplify_tol_m=simplify_tol_m,
            max_workers=max_workers,
            clear_cache=clear_cache,
            bbox=bbox,
        )


@router.get("/grid")
def grid(
    layer: str = Query(default="coarse", pattern=LAYER_PATTERN),
    bbox: str | None = Query(default=None, description=BBOX_DESCRIPTION),
    county: str | None = None,
    min_score: float | None = None,
    max_score: float | None = None,
    limit: int | None = None,
    w_restr: float = DEFAULT_RESTRICTIONS_WEIGHT,
    w_soil: float = DEFAULT_SOIL_WEIGHT,
    w_road: float = DEFAULT_ROAD_WEIGHT,
    compact: bool = Query(
        default=False, description="Only the properties that the map shows, rounded"
    ),
):
    with http_errors(400):
        feature_collection = query_grid(
            layer_name=layer,
            bbox=bbox,
            county=county,
            min_score=min_score,
            max_score=max_score,
            limit=limit,
            w_restr=w_restr,
            w_soil=w_soil,
            w_road=w_road,
            compact=compact,
        )
    # The JSON is ready-made by the database; re-encoding it in Python would cost seconds.
    return Response(content=feature_collection, media_type="application/json")


@router.get("/stats")
def stats(
    layer: str = Query(default="coarse", pattern=LAYER_PATTERN),
    bbox: str | None = Query(default=None, description=BBOX_DESCRIPTION),
    county: str | None = None,
    # Accepted for backwards compatibility; it has never filtered the result.
    classes: str | None = None,
    min_score: float | None = None,
    max_score: float | None = None,
    w_restr: float = DEFAULT_RESTRICTIONS_WEIGHT,
    w_soil: float = DEFAULT_SOIL_WEIGHT,
    w_road: float = DEFAULT_ROAD_WEIGHT,
):
    with http_errors(400):
        return query_stats(
            layer_name=layer,
            bbox=bbox,
            county=county,
            min_score=min_score,
            max_score=max_score,
            w_restr=w_restr,
            w_soil=w_soil,
            w_road=w_road,
        )


@router.get("/distribution")
def distribution(layer: str = Query(default="coarse", pattern=LAYER_PATTERN)):
    with http_errors(400):
        return query_distribution(layer_name=layer)


@router.get("/counties")
def counties():
    with http_errors(400):
        return {"items": get_counties()}
