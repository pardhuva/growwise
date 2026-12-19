from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import app_settings
from app.core.rate_limit import (
    account_login_failures,
    client_address,
    known_client_login_failures,
    login_attempts,
    login_failures,
    registrations,
)
from app.core.security import create_access_token, hash_password, verify_password
from app.core.sessions import (
    end_session,
    read_known_client,
    set_known_client,
    start_session,
)
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.auth import RegisterRequest, TokenResponse, UserAuthResponse

router = APIRouter(prefix="/auth", tags=["Authentication"])

# Checked when the email is unknown, so that takes as long as a wrong password
# and the response time does not reveal who has an account.
_UNKNOWN_USER_HASH = hash_password("no account has this password")


@router.post(
    "/register",
    response_model=UserAuthResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_user(
    user_data: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Register a new active user with an Argon2-hashed password."""
    registrations.hit(client_address(request))
    normalized_email = user_data.email.strip().lower()

    existing_user = (
        db.query(User)
        .filter(func.lower(User.email) == normalized_email)
        .first()
    )
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    new_user = User(
        name=user_data.name,
        email=normalized_email,
        password_hash=hash_password(user_data.password),
        is_active=True,
    )

    try:
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    set_known_client(response, new_user.email)
    return new_user


def _authenticate(
    request: Request,
    form_data: OAuth2PasswordRequestForm,
    db: Session,
) -> User:
    """Return the user for a correct email and password, limiting guesses."""
    normalized_email = form_data.username.strip().lower()
    address = client_address(request)
    failure_key = f"{address} {normalized_email}"
    use_account_cap = not app_settings.TRUSTED_PROXY_IPS.strip()
    known_client_id = (
        read_known_client(request, normalized_email) if use_account_cap else None
    )
    known_client_key = (
        f"{known_client_id} {normalized_email}" if known_client_id else None
    )
    login_attempts.hit(address)
    # Counted before checking the password, and forgotten if it is correct.
    login_failures.hit(failure_key)
    if use_account_cap:
        if known_client_key is not None:
            known_client_login_failures.hit(known_client_key)
        else:
            account_login_failures.hit(normalized_email)

    user = (
        db.query(User)
        .filter(func.lower(User.email) == normalized_email)
        .first()
    )

    stored_hash = user.password_hash if user else _UNKNOWN_USER_HASH
    if not verify_password(form_data.password, stored_hash) or not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )

    login_failures.reset(failure_key)
    if known_client_key is not None:
        known_client_login_failures.reset(known_client_key)
    # Valid password proof clears any unrecognized-device lock for this account.
    account_login_failures.reset(normalized_email)
    return user


@router.post("/login", response_model=TokenResponse)
def login_user(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    """Issue a Bearer token, for the API docs page and scripts."""
    user = _authenticate(request, form_data, db)
    return TokenResponse(
        access_token=create_access_token(subject=user.id), token_type="bearer"
    )


@router.post("/session", response_model=UserAuthResponse)
def start_web_session(
    request: Request,
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    """Sign the web app in with a cookie that scripts cannot read."""
    user = _authenticate(request, form_data, db)
    start_session(db, response, user.id)
    set_known_client(response, user.email)
    return user


@router.delete("/session", status_code=status.HTTP_204_NO_CONTENT)
def end_web_session(
    request: Request, response: Response, db: Session = Depends(get_db)
):
    """Sign the web app out. Works even when the session has already ended."""
    end_session(db, request, response)


@router.get("/me", response_model=UserAuthResponse)
def read_current_user(current_user: User = Depends(get_current_user)):
    """Return the authenticated user's safe account details."""
    return current_user
