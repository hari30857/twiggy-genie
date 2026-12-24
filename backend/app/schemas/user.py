from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

DietType = Literal["veg", "jain", "eggetarian", "nonveg"]

SUPPORTED_CITIES = (
    "Bengaluru",
    "Chennai",
    "Delhi",
    "Hyderabad",
    "Mumbai",
    "Pune",
)

SUPPORTED_ALLERGENS = (
    "dairy",
    "egg",
    "gluten",
    "peanut",
    "shellfish",
    "soy",
    "tree_nut",
)


def normalize_allergens(values: list[str] | None) -> list[str]:
    if not values:
        return []
    seen: set[str] = set()
    normalized: list[str] = []
    for item in values:
        cleaned = str(item).strip().lower()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            normalized.append(cleaned)
    return normalized


class ProfileInput(BaseModel):
    address: str | None = Field(default=None, max_length=500)
    address_street: str | None = Field(default=None, max_length=255)
    address_locality: str | None = Field(default=None, max_length=255)
    address_state: str | None = Field(default=None, max_length=100)
    address_pincode: str | None = Field(default=None, max_length=20)
    address_lat: float | None = Field(default=None, ge=-90, le=90)
    address_lng: float | None = Field(default=None, ge=-180, le=180)
    google_place_id: str | None = Field(default=None, max_length=255)
    diet: DietType = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=1, max_length=100)
    budget: int = Field(default=500, gt=0, le=100000)

    @field_validator("city")
    @classmethod
    def strip_city(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("City cannot be empty.")
        return cleaned

    @field_validator(
        "address",
        "address_street",
        "address_locality",
        "address_state",
        "address_pincode",
        "google_place_id",
    )
    @classmethod
    def strip_address_fields(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("allergens")
    @classmethod
    def clean_allergens(cls, value: list[str]) -> list[str]:
        return normalize_allergens(value)


class ProfileUpdateRequest(BaseModel):
    address: str | None = Field(default=None, max_length=500)
    address_street: str | None = Field(default=None, max_length=255)
    address_locality: str | None = Field(default=None, max_length=255)
    address_state: str | None = Field(default=None, max_length=100)
    address_pincode: str | None = Field(default=None, max_length=20)
    address_lat: float | None = Field(default=None, ge=-90, le=90)
    address_lng: float | None = Field(default=None, ge=-180, le=180)
    google_place_id: str | None = Field(default=None, max_length=255)
    diet: DietType | None = None
    allergens: list[str] | None = None
    city: str | None = Field(default=None, min_length=1, max_length=100)
    budget: int | None = Field(default=None, gt=0, le=100000)

    @field_validator("city")
    @classmethod
    def strip_city(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("City cannot be empty.")
        return cleaned

    @field_validator(
        "address",
        "address_street",
        "address_locality",
        "address_state",
        "address_pincode",
        "google_place_id",
    )
    @classmethod
    def strip_address_fields(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("allergens")
    @classmethod
    def clean_allergens(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return normalize_allergens(value)


class SignupRequest(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    profile: ProfileInput

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Name cannot be empty.")
        return cleaned


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: str


class ProfileResponse(BaseModel):
    user_id: str
    name: str
    email: str
    address: str | None = None
    address_street: str | None = None
    address_locality: str | None = None
    address_state: str | None = None
    address_pincode: str | None = None
    address_lat: float | None = None
    address_lng: float | None = None
    google_place_id: str | None = None
    diet: DietType
    allergens: list[str] = Field(default_factory=list)
    city: str
    budget: int
