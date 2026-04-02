from datetime import datetime
from typing import Optional, Dict, Any
from pydantic import BaseModel, EmailStr, Field, field_validator


# ── Tenant Schemas ────────────────────────────────────────────────────────────

class TenantCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    slug: str = Field(..., min_length=2, max_length=100, pattern=r"^[a-z0-9\-]+$")
    domain: Optional[str] = None
    plan: str = Field(default="free")
    max_users: int = Field(default=10, ge=1, le=10000)
    settings: Dict[str, Any] = Field(default_factory=dict)


class TenantUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=200)
    domain: Optional[str] = None
    is_active: Optional[bool] = None
    plan: Optional[str] = None
    max_users: Optional[int] = Field(None, ge=1, le=10000)
    settings: Optional[Dict[str, Any]] = None


class TenantResponse(BaseModel):
    id: str
    name: str
    slug: str
    domain: Optional[str]
    is_active: bool
    plan: str
    max_users: int
    settings: Dict[str, Any]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── TenantUser Schemas ────────────────────────────────────────────────────────

class TenantUserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=8)
    full_name: Optional[str] = Field(default="", max_length=255)
    role: str = Field(default="user")

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        allowed = {"admin", "manager", "hr", "finance", "procurement", "employee", "user"}
        if v not in allowed:
            raise ValueError(f"Role must be one of: {', '.join(sorted(allowed))}")
        return v


class TenantUserUpdate(BaseModel):
    full_name: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None


class TenantUserResponse(BaseModel):
    id: str
    tenant_id: str
    username: str
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── Auth Schemas ──────────────────────────────────────────────────────────────

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    tenant_id: str
    user_id: str
    role: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    tenant_slug: str
