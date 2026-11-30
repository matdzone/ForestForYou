import logging
from datetime import timedelta
from urllib.parse import urlsplit, urlunsplit

from fastapi import HTTPException, status
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.auth import (
    create_access_token,
    create_random_token,
    get_password_hash,
    verify_password,
)
from app.config import ALGORITHM, FRONTEND_URL, SECRET_KEY
from app.models import User
from app.schemas_auth import (
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
)
from app.services.email_service import send_password_reset_email
from app.utils.time import utc_now

logger = logging.getLogger(__name__)

PASSWORD_RESET_VALID_FOR = timedelta(hours=24)
MIN_PASSWORD_LENGTH = 8

INVALID_TOKEN_ERROR = HTTPException(status_code=401, detail="Neteisingas prisijungimo tokenas.")
PASSWORD_RULES_MESSAGE = (
    "Slaptažodis turi būti bent 8 simbolių, turėti bent vieną didžiąją raidę, "
    "bent vieną skaičių ir bent vieną specialų simbolį."
)
NAME_RULES_MESSAGE = "Įveskite vardą ir pavardę."


def build_authenticated_user_payload(user: User) -> dict:
    display_name = " ".join(part for part in [user.first_name, user.last_name] if part).strip()

    return {
        "id": user.id,
        "email": user.email,
        "name": display_name,
        "first_name": user.first_name,
        "last_name": user.last_name,
    }


def build_login_response(user: User) -> dict:
    return {
        "access_token": create_access_token(data={"sub": user.username}),
        "token_type": "bearer",
        "user": build_authenticated_user_payload(user),
    }


def assign_password_reset_token(user: User) -> str:
    user.reset_token = create_random_token()
    user.reset_token_expires = utc_now() + PASSWORD_RESET_VALID_FOR
    return user.reset_token


def clear_password_reset_state(user: User, new_password: str) -> None:
    user.hashed_password = get_password_hash(new_password)
    user.reset_token = None
    user.reset_token_expires = None


def decode_username_from_token(token: str) -> str:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError as exc:
        raise INVALID_TOKEN_ERROR from exc

    username = payload.get("sub")
    if not username:
        raise INVALID_TOKEN_ERROR

    return username


def get_user_by_login(db: Session, username_or_email: str) -> User | None:
    return (
        db.query(User)
        .filter((User.username == username_or_email) | (User.email == username_or_email))
        .first()
    )


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.query(User).filter(User.email == email).first()


def get_current_user_from_token(db: Session, token: str) -> User:
    username = decode_username_from_token(token)
    user = db.query(User).filter(User.username == username).first()
    if user is None:
        raise HTTPException(status_code=401, detail="Naudotojas nerastas.")
    return user


def validate_password_strength(password: str) -> None:
    has_upper = any(char.isupper() for char in password)
    has_digit = any(char.isdigit() for char in password)
    has_special = any(not char.isalnum() for char in password)

    if len(password) < MIN_PASSWORD_LENGTH or not has_upper or not has_digit or not has_special:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=PASSWORD_RULES_MESSAGE,
        )


def build_frontend_url(frontend_url: str) -> str:
    parsed = urlsplit(frontend_url.strip())
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path.rstrip("/"), "", ""))


def normalize_registration_name(user_data: RegisterRequest) -> tuple[str, str]:
    first_name = (user_data.first_name or "").strip()
    last_name = (user_data.last_name or "").strip()

    if (not first_name or not last_name) and user_data.name:
        name_parts = user_data.name.strip().split()
        first_name = first_name or (name_parts[0] if name_parts else "")
        last_name = last_name or (" ".join(name_parts[1:]) if len(name_parts) > 1 else "")

    if not first_name or not last_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=NAME_RULES_MESSAGE,
        )

    return first_name, last_name


def register_user(db: Session, user_data: RegisterRequest) -> dict:
    validate_password_strength(user_data.password)
    first_name, last_name = normalize_registration_name(user_data)

    existing_user = get_user_by_email(db, user_data.email)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Naudotojas su šiuo el. pašto adresu jau egzistuoja.",
        )

    db_user = User(
        username=user_data.email,
        email=user_data.email,
        first_name=first_name,
        last_name=last_name,
        hashed_password=get_password_hash(user_data.password),
        email_verified=True,
    )

    db.add(db_user)
    db.commit()
    db.refresh(db_user)

    return {
        "message": "Paskyra sukurta sėkmingai. Dabar galite prisijungti.",
        "user_id": db_user.id,
    }


def login_user(db: Session, user_data: LoginRequest) -> dict:
    user = get_user_by_login(db, user_data.username)
    if not user or not verify_password(user_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Neteisingas el. paštas arba slaptažodis.",
        )

    return build_login_response(user)


def create_password_reset_token(
    db: Session, request: ForgotPasswordRequest
) -> ForgotPasswordResponse:
    user = get_user_by_login(db, request.username)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El. paštas nerastas duomenų bazėje.",
        )

    token = assign_password_reset_token(user)
    db.commit()

    frontend_url = build_frontend_url(FRONTEND_URL)
    reset_link = f"{frontend_url}/#/reset-password-confirm?token={token}"

    try:
        send_password_reset_email(user.email, reset_link)
    except Exception as exc:
        logger.exception("Password reset email could not be sent")
        raise HTTPException(
            status_code=500,
            detail=f"Nepavyko išsiųsti el. laiško: {exc}",
        ) from exc

    return ForgotPasswordResponse(token="email_sent")


def reset_user_password(db: Session, request: ResetPasswordRequest) -> dict:
    user = (
        db.query(User)
        .filter(
            User.reset_token == request.token,
            User.reset_token_expires > utc_now(),
        )
        .first()
    )

    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nuoroda nebegalioja arba yra neteisinga.",
        )

    validate_password_strength(request.new_password)
    clear_password_reset_state(user, request.new_password)
    db.commit()

    return {"message": "Slaptažodis pakeistas sėkmingai."}
