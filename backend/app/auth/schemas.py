"""Pydantic request and response models for auth."""

from typing import Literal

from pydantic import BaseModel, Field

# The part of the university email before the domain, for example `h.medhat2446`.
Username = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9._]+$")


# Body of POST /auth/login.
class LoginRequest(BaseModel):
    email: str = Field(min_length=1)
    password: str = Field(min_length=1)


# Token returned after signing in or registering.
class LoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


# Body of POST /auth/register/request-code: the university username.
class RequestCodeRequest(BaseModel):
    username: str = Username


# Where the code was sent and how long it stays valid.
class RequestCodeResponse(BaseModel):
    email: str
    expires_in_seconds: int


# Body of POST /auth/register/verify: the username and the 6-digit code.
class VerifyCodeRequest(BaseModel):
    username: str = Username
    code: str = Field(pattern=r"^[0-9]{6}$")


# Short-lived token that allows setting the password.
class VerifyCodeResponse(BaseModel):
    registration_token: str


# Body of POST /auth/register/password.
class SetPasswordRequest(BaseModel):
    registration_token: str = Field(min_length=1)
    password: str = Field(min_length=8)
