import re
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

# The only subjects a student can choose. Must match the names in the questions table.
ALLOWED_SUBJECTS = ("Core Mathematics", "Elective Physics")


def _check_subject(value: str) -> str:
    cleaned = (value or "").strip()
    if cleaned not in ALLOWED_SUBJECTS:
        raise ValueError(f"Subject must be one of: {', '.join(ALLOWED_SUBJECTS)}")
    return cleaned


NAME_PATTERN = re.compile(r"[A-Za-z][A-Za-z' \-]{0,39}")


def check_password_rules(v: str) -> str:
    if len(v.encode('utf-8')) > 72:
        raise ValueError("Password cannot exceed 72 bytes")
    if len(v) < 8:
        raise ValueError("Password must be at least 8 characters long")
    if not re.search(r"[A-Z]", v):
        raise ValueError("Password must contain at least one uppercase letter")
    if not re.search(r"\d", v):
        raise ValueError("Password must contain at least one number")
    if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", v):
        raise ValueError("Password must contain at least one special character")
    return v


class UserRegisterRequest(BaseModel):
    email: EmailStr
    password: str
    first_name: str = ""
    surname: str = ""
    # Legacy field: older clients send one name. It is split into first name and surname.
    full_name: Optional[str] = None
    phone: Optional[str] = Field(None, description="Optional Ghanaian mobile number: 10 digits if given")
    subjects: List[str] = Field(
        ...,
        min_length=1,
        max_length=2,
        description="One or both of: Core Mathematics, Elective Physics",
    )

    @model_validator(mode="before")
    @classmethod
    def split_legacy_name(cls, data):
        if isinstance(data, dict) and not data.get("first_name") and data.get("full_name"):
            parts = str(data["full_name"]).split()
            data = {**data, "first_name": parts[0] if parts else "", "surname": " ".join(parts[1:])}
        return data

    @model_validator(mode="after")
    def check_names(self):
        first = (self.first_name or "").strip()
        surname = (self.surname or "").strip()
        if not first or not surname:
            raise ValueError("Enter your first name and surname")
        for label, value in (("First name", first), ("Surname", surname)):
            if not NAME_PATTERN.fullmatch(value):
                raise ValueError(f"{label} may contain only letters, spaces, hyphens and apostrophes")
        self.first_name = first
        self.surname = surname
        self.full_name = f"{first} {surname}"
        return self

    @field_validator('email')
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator('email')
    def require_gmail(cls, v: str) -> str:
        # Gmail local parts are 6 to 30 characters: letters, digits and dots,
        # not starting or ending with a dot.
        if not re.fullmatch(r"[a-z0-9](?:[a-z0-9.]{4,28}[a-z0-9])@gmail\.com", v):
            raise ValueError("Sign up with a Gmail address ending in @gmail.com")
        return v

    @field_validator('phone')
    def validate_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        digits = re.sub(r"[\s-]", "", v)
        if not re.fullmatch(r"\d{10}", digits):
            raise ValueError("Phone number must be exactly 10 digits")
        return digits

    @field_validator('password')
    def validate_password(cls, v: str) -> str:
        return check_password_rules(v)

    @field_validator('subjects')
    def validate_subjects(cls, v: List[str]) -> List[str]:
        cleaned: List[str] = []
        for subject in v:
            checked = _check_subject(subject)
            if checked not in cleaned:
                cleaned.append(checked)
        if not cleaned:
            raise ValueError("Choose at least one subject")
        return cleaned


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str

    @field_validator('email')
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()


class SubjectEnrolRequest(BaseModel):
    subject: str

    @field_validator('subject')
    def validate_subject(cls, v: str) -> str:
        return _check_subject(v)


class SubjectAddedResponse(BaseModel):
    subject: str
    current_tier: str
    diagnostic_completed: bool


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: str


class UserProfileResponse(BaseModel):
    id: str
    email: str
    first_name: Optional[str] = None
    full_name: Optional[str] = None
    created_at: str


class AccountDetailsResponse(BaseModel):
    email: str
    full_name: str
    created_at: str
    is_researcher: bool = False


class AccountDeleteRequest(BaseModel):
    password: str


class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str

    @field_validator('new_password')
    def validate_new_password(cls, v: str) -> str:
        return check_password_rules(v)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class PasswordResetRequest(BaseModel):
    access_token: str
    new_password: str

    @field_validator('new_password')
    def validate_new_password(cls, v: str) -> str:
        return check_password_rules(v)
