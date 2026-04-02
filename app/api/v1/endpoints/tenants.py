from typing import List
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, require_role, TokenData
from app.services.tenant_service import TenantService
from app.schemas.tenant import (
    TenantCreate, TenantUpdate, TenantResponse,
    TenantUserCreate, TenantUserUpdate, TenantUserResponse,
)

router = APIRouter(prefix="/tenants", tags=["Tenants"])


# ── Tenant Endpoints ──────────────────────────────────────────────────────────

@router.post("/", response_model=TenantResponse, status_code=201, summary="Create a new tenant")
async def create_tenant(
    data: TenantCreate,
    db: AsyncSession = Depends(get_db),
):
    svc = TenantService(db)
    return await svc.create_tenant(data)


@router.get("/", response_model=List[TenantResponse], summary="List all tenants")
async def list_tenants(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _: TokenData = Depends(require_role("admin")),
):
    svc = TenantService(db)
    return await svc.list_tenants(page=page, page_size=page_size)


@router.get("/{tenant_id}", response_model=TenantResponse, summary="Get tenant by ID")
async def get_tenant(
    tenant_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
):
    svc = TenantService(db)
    return await svc.get_tenant(tenant_id)


@router.patch("/{tenant_id}", response_model=TenantResponse, summary="Update a tenant")
async def update_tenant(
    tenant_id: str,
    data: TenantUpdate,
    db: AsyncSession = Depends(get_db),
    _: TokenData = Depends(require_role("admin")),
):
    svc = TenantService(db)
    return await svc.update_tenant(tenant_id, data)


@router.delete("/{tenant_id}", status_code=204, summary="Delete a tenant")
async def delete_tenant(
    tenant_id: str,
    db: AsyncSession = Depends(get_db),
    _: TokenData = Depends(require_role("admin")),
):
    svc = TenantService(db)
    await svc.delete_tenant(tenant_id)


# ── TenantUser Endpoints ──────────────────────────────────────────────────────

@router.post(
    "/{tenant_id}/users",
    response_model=TenantUserResponse,
    status_code=201,
    summary="Create user in a tenant",
)
async def create_user(
    tenant_id: str,
    data: TenantUserCreate,
    db: AsyncSession = Depends(get_db),
    _: TokenData = Depends(require_role("admin", "manager")),
):
    svc = TenantService(db)
    return await svc.create_user(tenant_id, data)


@router.get(
    "/{tenant_id}/users",
    response_model=List[TenantUserResponse],
    summary="List users in a tenant",
)
async def list_users(
    tenant_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    _: TokenData = Depends(require_role("admin", "manager")),
):
    svc = TenantService(db)
    return await svc.list_users(tenant_id, page=page, page_size=page_size)


@router.get(
    "/{tenant_id}/users/{user_id}",
    response_model=TenantUserResponse,
    summary="Get a specific user",
)
async def get_user(
    tenant_id: str,
    user_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
):
    svc = TenantService(db)
    return await svc.get_user(user_id, tenant_id)


@router.patch(
    "/{tenant_id}/users/{user_id}",
    response_model=TenantUserResponse,
    summary="Update a user",
)
async def update_user(
    tenant_id: str,
    user_id: str,
    data: TenantUserUpdate,
    db: AsyncSession = Depends(get_db),
    _: TokenData = Depends(require_role("admin", "manager")),
):
    svc = TenantService(db)
    return await svc.update_user(user_id, tenant_id, data)


@router.delete(
    "/{tenant_id}/users/{user_id}",
    status_code=204,
    summary="Delete a user",
)
async def delete_user(
    tenant_id: str,
    user_id: str,
    db: AsyncSession = Depends(get_db),
    _: TokenData = Depends(require_role("admin")),
):
    svc = TenantService(db)
    await svc.delete_user(user_id, tenant_id)
