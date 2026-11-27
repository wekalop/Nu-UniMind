"""Pydantic request and response models for auth."""

from typing import Literal

from pydantic import BaseModel, Field

# The part of the university email before the domain, for example `h.medhat2446`.
Username = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9._]+$")


class LoginRequest(BaseModel):
    email: str = Field(min_length=1)
    password: str = Field(min_length=1)


class LoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class RequestCodeRequest(BaseModel):
    username: str = Username


class RequestCodeResponse(BaseModel):
    email: str
    expires_in_seconds: int


class VerifyCodeRequest(BaseModel):
    username: str = Username
    code: str = Field(pattern=r"^[0-9]{6}$")


class VerifyCodeResponse(BaseModel):
    registration_token: str


class SetPasswordRequest(BaseModel):
    registration_token: str = Field(min_length=1)
    password: str = Field(min_length=8, max_length=72)


class ResetTokenResponse(BaseModel):
    reset_token: str


class ResetPasswordRequest(BaseModel):
    reset_token: str = Field(min_length=1)
    password: str = Field(min_length=8, max_length=72)
