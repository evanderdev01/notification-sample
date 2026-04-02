from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import verify_password, create_access_token
from app.config.settings import settings
from app.services.tenant_service import TenantService
from app.schemas.tenant import Token

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/token", response_model=Token, summary="Login and get access token")
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    """
    Authenticate with `username` = email and `password`.
    Include `client_id` = tenant_slug for tenant identification.
    """
    tenant_slug = form_data.client_id
    if not tenant_slug:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="client_id (tenant_slug) is required",
        )

    svc = TenantService(db)
    tenant = await svc.get_tenant_by_slug(tenant_slug)
    if not tenant.is_active:
        raise HTTPException(status_code=403, detail="Tenant is suspended")

    user = await svc.get_user_by_email(form_data.username, tenant.id)
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=403, detail="User account is disabled")

    access_token = create_access_token(
        subject=user.id,
        tenant_id=tenant.id,
        role=user.role,
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
    )
    return Token(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.access_token_expire_minutes * 60,
        tenant_id=tenant.id,
        user_id=user.id,
        role=user.role,
    )
