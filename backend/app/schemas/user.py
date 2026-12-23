
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal


DietType = Literal["veg", "jain", "eggetarian", "nonveg"]


class ProfileInput(BaseModel):
    address: str | None = None
    diet: DietType = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str
    budget: int = Field(default=500, gt=0)


class SignupRequest(BaseModel):
    name: str
    email: str
    password: str = Field(min_length=8)
    profile: ProfileInput


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: str


class ProfileResponse(ProfileInput):
    model_config = ConfigDict(from_attributes=True)
