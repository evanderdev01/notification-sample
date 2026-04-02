from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import Depends, Header, HTTPException, status

from app.core.database import get_db
from app.core.security import get_current_user, TokenData


async def get_session(db: AsyncSession = Depends(get_db)) -> AsyncGenerator[AsyncSession, None]:
    yield db


async def get_tenant_id(
    x_tenant_id: str = Header(..., alias="X-Tenant-ID"),
) -> str:
    if not x_tenant_id or not x_tenant_id.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="X-Tenant-ID header is required",
        )
    return x_tenant_id.strip()


async def get_validated_tenant(
    x_tenant_id: str = Header(..., alias="X-Tenant-ID"),
    current_user: TokenData = Depends(get_current_user),
) -> str:
    """Ensures the token's tenant matches the header tenant."""
    if x_tenant_id != current_user.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant mismatch between token and header",
        )
    return x_tenant_id
