from pydantic import BaseModel, EmailStr


class RegisterRequest(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    name: str | None = None
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    username: EmailStr
    password: str


class ForgotPasswordRequest(BaseModel):
    username: str


class ForgotPasswordResponse(BaseModel):
    token: str


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str
