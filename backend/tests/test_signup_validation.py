import pytest
from pydantic import ValidationError
from app.models.auth import UserRegisterRequest

BASE = dict(email="student.test@gmail.com", password="Abcdef1!", full_name="Test Student",
            subjects=["Core Mathematics"])


@pytest.mark.parametrize("raw,expected", [
    ("0241234567", "0241234567"),
    ("024 123 4567", "0241234567"),
    ("024-123-4567", "0241234567"),
])
def test_accepts_ten_digit_numbers(raw, expected):
    assert UserRegisterRequest(**BASE, phone=raw).phone == expected


@pytest.mark.parametrize("raw", ["12345", "024123456789", "02412345a7", ""])
def test_rejects_wrong_phone_numbers(raw):
    with pytest.raises(ValidationError):
        UserRegisterRequest(**BASE, phone=raw)


@pytest.mark.parametrize("email", ["ray.smith99@gmail.com", "abcdef@gmail.com"])
def test_accepts_gmail_addresses(email):
    assert UserRegisterRequest(**{**BASE, "email": email}, phone="0241234567").email == email


@pytest.mark.parametrize("email", ["ray@example.com", "ray@yahoo.com", "ray@gmail.co", "ray@gmail.com", "ray@googlemail.com", "ab@gmail.com", ".ray@gmail.com", "ray.@gmail.com", "ray@mail.gmail.com"])
def test_rejects_non_gmail_addresses(email):
    with pytest.raises(ValidationError):
        UserRegisterRequest(**{**BASE, "email": email}, phone="0241234567")


@pytest.mark.parametrize("email", ["not-an-email", "a@", "student@"])
def test_rejects_invalid_email(email):
    with pytest.raises(ValidationError):
        UserRegisterRequest(**{**BASE, "email": email}, phone="0241234567")
