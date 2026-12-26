
from pydantic import BaseModel, EmailStr


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class LoginResponse(BaseModel):
    authenticated: bool = True
    user_id: str


class LogoutResponse(BaseModel):
    authenticated: bool = False
    message: str = "Logged out"
