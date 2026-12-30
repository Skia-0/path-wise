from fastapi import APIRouter, Request, Depends
from app.utils.rate_limiter import limiter
from app.models.auth import (
    UserRegisterRequest,
    UserLoginRequest,
    TokenResponse,
    UserProfileResponse,
    SubjectEnrolRequest,
    SubjectAddedResponse,
    AccountDetailsResponse,
    AccountDeleteRequest,
    PasswordChangeRequest,
    ForgotPasswordRequest,
    PasswordResetRequest,
)
from app.services.auth_service import (
    register_user,
    login_user,
    get_current_user,
    enrol_subject,
    get_account_details,
    delete_account,
    change_password,
    send_password_reset,
    reset_password,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


@router.post("/signup", response_model=TokenResponse)
def signup(payload: UserRegisterRequest):
    return register_user(payload)


@router.post("/login", response_model=TokenResponse)
@limiter.limit("5/15minutes")
def login(request: Request, payload: UserLoginRequest):
    return login_user(payload)


@router.get("/me", response_model=UserProfileResponse)
def get_profile(current_user: UserProfileResponse = Depends(get_current_user)):
    return current_user


@router.post("/subjects", response_model=SubjectAddedResponse, status_code=201)
def add_subject(
    payload: SubjectEnrolRequest,
    current_user: UserProfileResponse = Depends(get_current_user),
):
    """Adds the second subject to an existing account. Returns 409 if it is already there."""
    return enrol_subject(current_user.id, payload.subject)


@router.get("/profile", response_model=AccountDetailsResponse)
def account_details(current_user: UserProfileResponse = Depends(get_current_user)):
    return get_account_details(current_user.id)


@router.post("/delete-account")
@limiter.limit("5/15minutes")
def remove_account(
    request: Request,
    payload: AccountDeleteRequest,
    current_user: UserProfileResponse = Depends(get_current_user),
):
    """Permanently deletes the signed-in user's account and records."""
    delete_account(current_user.id, current_user.email, payload.password)
    return {"status": "deleted"}


@router.post("/change-password")
@limiter.limit("5/15minutes")
def update_password(
    request: Request,
    payload: PasswordChangeRequest,
    current_user: UserProfileResponse = Depends(get_current_user),
):
    change_password(current_user.id, current_user.email, payload.current_password, payload.new_password)
    return {"status": "changed"}


@router.post("/forgot-password")
@limiter.limit("5/15minutes")
def forgot_password(request: Request, payload: ForgotPasswordRequest):
    send_password_reset(payload.email)
    return {"status": "ok"}


@router.post("/reset-password")
@limiter.limit("5/15minutes")
def set_new_password(request: Request, payload: PasswordResetRequest):
    reset_password(payload.access_token, payload.new_password)
    return {"status": "changed"}
