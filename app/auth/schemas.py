from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Name cannot be blank.")
        return cleaned

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@", 1)[-1]:
            raise ValueError("Invalid email address.")
        return cleaned


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_login_email(cls, value: str) -> str:
        return value.strip().lower()


class UserResponse(BaseModel):
    id: str
    name: str
    email: str
    age: int | None = None
    pronouns: str | None = None
    institute: str | None = None
    position: str | None = None
    profile_photo_url: str | None = None
    created_at: datetime


class AuthMessageResponse(BaseModel):
    message: str


class UpdateProfileRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    age: int | None = Field(default=None, ge=13, le=120)
    pronouns: str | None = Field(default=None, max_length=64)
    institute: str | None = Field(default=None, max_length=200)
    position: str | None = Field(default=None, max_length=120)

    @field_validator("name")
    @classmethod
    def validate_profile_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2 or len(cleaned) > 100:
            raise ValueError("Name must be between 2 and 100 characters.")
        return cleaned

    @field_validator("pronouns", "institute", "position")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None
