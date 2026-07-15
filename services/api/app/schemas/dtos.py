from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field, HttpUrl


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserRead(BaseModel):
    id: UUID
    email: EmailStr
    full_name: str | None = None
    is_active: bool

    class Config:
        from_attributes = True


class AuthConfig(BaseModel):
    test_email: EmailStr | None = None
    test_username: str | None = None
    test_password: str | None = None
    otp_placeholder: str | None = None
    authentication_url: HttpUrl | None = None


class TestRunCreate(BaseModel):
    target_url: HttpUrl
    auth_config: AuthConfig | None = None
    exclusions: list[str] = []
    priority_pages: list[HttpUrl] = []


class TestRunRead(BaseModel):
    id: UUID
    target_url: str
    status: str
    totals: dict
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None

    class Config:
        from_attributes = True


class BugRead(BaseModel):
    id: UUID
    severity: str
    title: str
    description: str
    expected_behavior: str
    actual_behavior: str
    steps_to_reproduce: list[str]
    recommendation: str
    evidence: dict
    jira_key: str | None = None

    class Config:
        from_attributes = True
