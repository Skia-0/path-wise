import os
from datetime import datetime, timedelta, timezone
from typing import Optional

import httpx
from jose import jwt, JWTError
from fastapi import HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from supabase import ClientOptions, create_client

from app.config import get_settings
from app.db.supabase_client import supabase_admin
from app.models.auth import (
    UserRegisterRequest,
    UserLoginRequest,
    TokenResponse,
    UserProfileResponse,
    SubjectAddedResponse,
    AccountDetailsResponse,
)
from app.utils.logger import logger

settings = get_settings()
security = HTTPBearer()

DEFAULT_TIER = "Beginner"

# Every table that holds rows about one user. Answers go first because they refer to the attempts.
USER_DATA_TABLES = (
    "attempt_answers",
    "seen_questions",
    "sus_responses",
    "app_events",
    "practice_sessions",
    "diagnostic_attempts",
    "user_subjects",
)


def create_access_token(user_id: str, email: str, first_name: Optional[str] = None) -> str:
    expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    expire = datetime.now(timezone.utc) + expires_delta
    payload = {
        "sub": user_id,
        "email": email,
        "exp": expire,
        "iat": datetime.now(timezone.utc)
    }
    if first_name:
        payload["first_name"] = first_name
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def _get_auth_client():
    """
    Returns a separate Supabase client used only for password sign-in.
    sign_in_with_password() attaches the user's session to the client it is called on.
    If that were the shared service_role client, every later database query in this
    process would run as the end user, and RLS would block the backend's writes.
    """
    url = os.getenv("SUPABASE_URL", "")
    anon_key = os.getenv("SUPABASE_ANON_KEY", "")
    if not url or not anon_key:
        raise RuntimeError("SUPABASE_URL or SUPABASE_ANON_KEY is missing from your .env file.")
    return create_client(url, anon_key)


def _rollback_auth_user(user_id: str) -> None:
    """Removes an auth user whose subject setup failed, so the same email can sign up again."""
    try:
        supabase_admin.auth.admin.delete_user(user_id)
        logger.info(f"Rolled back auth user {user_id} after failed subject setup")
    except Exception as e:
        logger.error(f"Could not roll back auth user {user_id}: {str(e)}")


def register_user(payload: UserRegisterRequest) -> TokenResponse:
    # Step 1: create the sign-in account
    try:
        auth_res = supabase_admin.auth.admin.create_user({
            "email": payload.email,
            "password": payload.password,
            "email_confirm": True,
            "user_metadata": {
                "first_name": payload.first_name,
                "surname": payload.surname,
                "full_name": payload.full_name,
                **({"phone": payload.phone} if payload.phone else {}),
            }
        })
        user_id = auth_res.user.id
    except Exception as e:
        logger.error(f"User registration failed for {payload.email}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "An account with this email already exists. Log in instead."
                if "already" in str(e).lower()
                else "Could not create your account. Please check your details and try again."
            )
        )

    # Step 2: create one user_subjects row per chosen subject only
    try:
        for subject in payload.subjects:
            supabase_admin.table("user_subjects").insert({
                "user_id": user_id,
                "subject": subject,
                "current_tier": DEFAULT_TIER,
                "diagnostic_completed": False,
            }).execute()
    except Exception as e:
        logger.error(f"Subject setup failed for {payload.email}: {str(e)}")
        _rollback_auth_user(user_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not set up your subjects. Please try signing up again."
        )

    token = create_access_token(user_id=user_id, email=payload.email, first_name=payload.first_name)
    logger.info(f"Registered user {payload.email} ({user_id}) with subjects: {', '.join(payload.subjects)}")
    return TokenResponse(access_token=token, user_id=user_id, email=payload.email)


def enrol_subject(user_id: str, subject: str) -> SubjectAddedResponse:
    """Adds a subject to an existing account. Starts at Beginner with no diagnostic done."""
    try:
        existing = (
            supabase_admin.table("user_subjects")
            .select("subject")
            .eq("user_id", user_id)
            .eq("subject", subject)
            .execute()
        )
    except Exception as e:
        logger.error(f"Subject lookup failed for {user_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not check your subjects right now. Please try again."
        )

    if existing.data:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{subject} is already on your account."
        )

    try:
        supabase_admin.table("user_subjects").insert({
            "user_id": user_id,
            "subject": subject,
            "current_tier": DEFAULT_TIER,
            "diagnostic_completed": False,
        }).execute()
    except Exception as e:
        logger.error(f"Could not add subject {subject} for {user_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not add the subject right now. Please try again."
        )

    logger.info(f"Added subject {subject} for user {user_id}")
    return SubjectAddedResponse(
        subject=subject,
        current_tier=DEFAULT_TIER,
        diagnostic_completed=False,
    )


def login_user(payload: UserLoginRequest) -> TokenResponse:
    auth_client = _get_auth_client()

    try:
        auth_res = auth_client.auth.sign_in_with_password({
            "email": payload.email,
            "password": payload.password
        })

        if not auth_res.user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password"
            )

        user_id = auth_res.user.id
        meta = getattr(auth_res.user, "user_metadata", None) or {}
        token = create_access_token(user_id=user_id, email=payload.email, first_name=meta.get("first_name"))
        logger.info(f"User logged in successfully: {payload.email}")
        return TokenResponse(access_token=token, user_id=user_id, email=payload.email)

    except HTTPException:
        raise

    except httpx.HTTPError as e:
        # Network problem reaching Supabase Auth (timeouts, connection resets).
        # This is not a wrong password, so do not return 401.
        logger.error(f"Supabase Auth unreachable during login for {payload.email}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Login service is temporarily unreachable. Please try again in a moment."
        )

    except Exception as e:
        logger.warning(f"Failed login attempt for {payload.email}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials"
        )


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> UserProfileResponse:
    token = credentials.credentials
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        user_id: str = payload.get("sub")
        email: str = payload.get("email")
        if user_id is None or email is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    # Fast local profile response built from verified JWT payload.
    # Tokens issued before the name split have no first_name claim; fall back to the email.
    first_name = payload.get("first_name") or email.split("@")[0].capitalize()
    return UserProfileResponse(
        id=user_id,
        email=email,
        first_name=first_name,
        full_name=first_name,
        created_at=datetime.now(timezone.utc).isoformat()
    )

def get_account_details(user_id: str) -> AccountDetailsResponse:
    """Reads the name and sign-up date from the sign-in account. The JWT does not hold them."""
    try:
        user = supabase_admin.auth.admin.get_user_by_id(user_id).user
    except Exception as e:
        logger.error(f"Could not load account details for {user_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not load your profile right now. Please try again."
        )
    meta = getattr(user, "user_metadata", None) or {}
    created = user.created_at
    return AccountDetailsResponse(
        email=user.email or "",
        full_name=meta.get("full_name") or meta.get("first_name") or "",
        created_at=created.isoformat() if hasattr(created, "isoformat") else str(created),
        is_researcher=is_researcher(user_id),
    )


def is_researcher(user_id: str) -> bool:
    """RESEARCHER_USER_IDS is a comma-separated list of user ids. With none set, nobody has access."""
    allowed = {item.strip() for item in os.getenv("RESEARCHER_USER_IDS", "").split(",") if item.strip()}
    return str(user_id) in allowed


def _password_is_correct(user_id: str, email: str, password: str) -> bool:
    """Checks a signed-in user's password. A network failure is raised as a 503, not as a wrong password."""
    try:
        signed_in = _get_auth_client().auth.sign_in_with_password({"email": email, "password": password})
        return bool(signed_in.user) and str(signed_in.user.id) == str(user_id)
    except httpx.HTTPError as e:
        logger.error(f"Supabase Auth unreachable during a password check for {user_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not check your password right now. Nothing was changed."
        )
    except Exception:
        return False


def _set_password(user_id: str, new_password: str) -> None:
    try:
        supabase_admin.auth.admin.update_user_by_id(user_id, {"password": new_password})
    except Exception as e:
        logger.error(f"Could not update the password for {user_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not save the new password. Please try again."
        )


def change_password(user_id: str, email: str, current_password: str, new_password: str) -> None:
    if not _password_is_correct(user_id, email, current_password):
        # 403 and not 401: the frontend signs the user out on a 401.
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Your current password is not correct.")
    _set_password(user_id, new_password)
    logger.info(f"Password changed for {user_id}")


def send_password_reset(email: str) -> None:
    """
    Asks Supabase to email a reset link. The caller always gives the same reply, so nobody
    can use this to find out which emails have accounts.
    """
    redirect_to = os.getenv("FRONTEND_URL", "https://path-wise-kmd3.vercel.app").rstrip("/") + "/"
    try:
        # The implicit flow puts the token in the link, so it also works on another device.
        client = create_client(
            os.getenv("SUPABASE_URL", ""),
            os.getenv("SUPABASE_ANON_KEY", ""),
            ClientOptions(flow_type="implicit"),
        )
        client.auth.reset_password_for_email(email.strip().lower(), {"redirect_to": redirect_to})
    except Exception as e:
        logger.error(f"Password reset email was not sent: {str(e)}")


def reset_password(access_token: str, new_password: str) -> None:
    try:
        user = _get_auth_client().auth.get_user(access_token).user
        user_id = user.id
    except Exception as e:
        logger.warning(f"Rejected a password reset link: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This reset link has expired or was already used. Ask for a new one."
        )
    _set_password(user_id, new_password)
    logger.info(f"Password reset by email for {user_id}")


def delete_account(user_id: str, email: str, password: str) -> None:
    """Deletes the user's records and then the sign-in account. The password is checked first."""
    if not _password_is_correct(user_id, email, password):
        # 403 and not 401: the frontend signs the user out on a 401.
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="That password is not correct. Nothing was deleted."
        )

    try:
        for table in USER_DATA_TABLES:
            supabase_admin.table(table).delete().eq("user_id", user_id).execute()
        supabase_admin.auth.admin.delete_user(user_id)
    except Exception as e:
        # The sign-in account is removed last, so the user can still log in and try again.
        logger.error(f"Account deletion stopped part-way for {user_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="We could not delete everything. Please try again."
        )
    logger.info(f"Deleted account {user_id} and its records")
