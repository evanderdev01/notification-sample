import logging
from typing import Optional, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status

from app.models.tenant import Tenant, TenantUser
from app.schemas.tenant import TenantCreate, TenantUpdate, TenantUserCreate, TenantUserUpdate
from app.core.security import hash_password

logger = logging.getLogger(__name__)


class TenantService:
    def __init__(self, db: AsyncSession):
        self.db = db

    # ── Tenant CRUD ───────────────────────────────────────────────────────────

    async def create_tenant(self, data: TenantCreate) -> Tenant:
        existing = await self.db.execute(
            select(Tenant).where(Tenant.slug == data.slug)
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Tenant with slug '{data.slug}' already exists",
            )
        tenant = Tenant(**data.model_dump())
        self.db.add(tenant)
        await self.db.commit()
        await self.db.refresh(tenant)
        logger.info("Tenant created: %s", tenant.id)
        return tenant

    async def get_tenant(self, tenant_id: str) -> Tenant:
        result = await self.db.execute(
            select(Tenant).where(Tenant.id == tenant_id)
        )
        tenant = result.scalar_one_or_none()
        if not tenant:
            raise HTTPException(status_code=404, detail="Tenant not found")
        return tenant

    async def get_tenant_by_slug(self, slug: str) -> Tenant:
        result = await self.db.execute(
            select(Tenant).where(Tenant.slug == slug)
        )
        tenant = result.scalar_one_or_none()
        if not tenant:
            raise HTTPException(status_code=404, detail="Tenant not found")
        return tenant

    async def list_tenants(self, page: int = 1, page_size: int = 20) -> List[Tenant]:
        result = await self.db.execute(
            select(Tenant)
            .order_by(Tenant.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(result.scalars().all())

    async def update_tenant(self, tenant_id: str, data: TenantUpdate) -> Tenant:
        tenant = await self.get_tenant(tenant_id)
        for key, value in data.model_dump(exclude_none=True).items():
            setattr(tenant, key, value)
        await self.db.commit()
        await self.db.refresh(tenant)
        return tenant

    async def delete_tenant(self, tenant_id: str) -> None:
        tenant = await self.get_tenant(tenant_id)
        await self.db.delete(tenant)
        await self.db.commit()

    # ── TenantUser CRUD ───────────────────────────────────────────────────────

    async def create_user(self, tenant_id: str, data: TenantUserCreate) -> TenantUser:
        # Verify tenant exists
        await self.get_tenant(tenant_id)

        # Check uniqueness within tenant
        existing = await self.db.execute(
            select(TenantUser).where(
                TenantUser.tenant_id == tenant_id,
                TenantUser.email == data.email,
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="User with this email already exists in this tenant",
            )

        user = TenantUser(
            tenant_id=tenant_id,
            username=data.username,
            email=data.email,
            hashed_password=hash_password(data.password),
            full_name=data.full_name or "",
            role=data.role,
        )
        self.db.add(user)
        await self.db.commit()
        await self.db.refresh(user)
        return user

    async def get_user(self, user_id: str, tenant_id: str) -> TenantUser:
        result = await self.db.execute(
            select(TenantUser).where(
                TenantUser.id == user_id,
                TenantUser.tenant_id == tenant_id,
            )
        )
        user = result.scalar_one_or_none()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        return user

    async def get_user_by_email(self, email: str, tenant_id: str) -> Optional[TenantUser]:
        result = await self.db.execute(
            select(TenantUser).where(
                TenantUser.email == email,
                TenantUser.tenant_id == tenant_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_users(
        self,
        tenant_id: str,
        page: int = 1,
        page_size: int = 20,
    ) -> List[TenantUser]:
        result = await self.db.execute(
            select(TenantUser)
            .where(TenantUser.tenant_id == tenant_id)
            .order_by(TenantUser.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(result.scalars().all())

    async def update_user(
        self, user_id: str, tenant_id: str, data: TenantUserUpdate
    ) -> TenantUser:
        user = await self.get_user(user_id, tenant_id)
        for key, value in data.model_dump(exclude_none=True).items():
            setattr(user, key, value)
        await self.db.commit()
        await self.db.refresh(user)
        return user

    async def delete_user(self, user_id: str, tenant_id: str) -> None:
        user = await self.get_user(user_id, tenant_id)
        await self.db.delete(user)
        await self.db.commit()
