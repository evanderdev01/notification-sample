from typing import List
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user, TokenData
from app.core.dependencies import get_validated_tenant
from app.services.notification_service import NotificationService
from app.schemas.notification import (
    NotificationCreate,
    NotificationBroadcast,
    NotificationResponse,
    NotificationMarkRead,
    FCMTokenRegister,
    FCMTokenResponse,
)

router = APIRouter(prefix="/notifications", tags=["Notifications"])


# ── Send ──────────────────────────────────────────────────────────────────────

@router.post(
    "/send",
    response_model=NotificationResponse,
    status_code=201,
    summary="Send a notification to a single user",
)
async def send_notification(
    data: NotificationCreate,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
    tenant_id: str = Depends(get_validated_tenant),
):
    svc = NotificationService(db)
    return await svc.send(tenant_id=tenant_id, data=data, sender_id=current_user.user_id)


@router.post(
    "/broadcast",
    response_model=List[NotificationResponse],
    status_code=201,
    summary="Broadcast notifications to multiple users",
)
async def broadcast_notification(
    data: NotificationBroadcast,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
    tenant_id: str = Depends(get_validated_tenant),
):
    svc = NotificationService(db)
    return await svc.broadcast(tenant_id=tenant_id, data=data, sender_id=current_user.user_id)


# ── Query ─────────────────────────────────────────────────────────────────────

@router.get(
    "/me",
    response_model=List[NotificationResponse],
    summary="Get my notifications",
)
async def my_notifications(
    unread_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
    tenant_id: str = Depends(get_validated_tenant),
):
    svc = NotificationService(db)
    return await svc.list_for_user(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        unread_only=unread_only,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/me/read",
    summary="Mark specific notifications as read",
)
async def mark_read(
    data: NotificationMarkRead,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
    tenant_id: str = Depends(get_validated_tenant),
):
    svc = NotificationService(db)
    count = await svc.mark_read(tenant_id, current_user.user_id, data.notification_ids)
    return {"marked_read": count}


@router.post(
    "/me/read-all",
    summary="Mark all notifications as read",
)
async def mark_all_read(
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
    tenant_id: str = Depends(get_validated_tenant),
):
    svc = NotificationService(db)
    count = await svc.mark_all_read(tenant_id, current_user.user_id)
    return {"marked_read": count}


# ── FCM Token Management ──────────────────────────────────────────────────────

@router.post(
    "/fcm/register",
    response_model=FCMTokenResponse,
    status_code=201,
    summary="Register a device FCM token",
)
async def register_fcm_token(
    data: FCMTokenRegister,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
    tenant_id: str = Depends(get_validated_tenant),
):
    svc = NotificationService(db)
    return await svc.register_fcm_token(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
        data=data,
    )


@router.delete(
    "/fcm/deregister",
    status_code=204,
    summary="Deregister a device FCM token",
)
async def deregister_fcm_token(
    data: FCMTokenRegister,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
    _: str = Depends(get_validated_tenant),
):
    svc = NotificationService(db)
    await svc.deactivate_fcm_token(data.token, current_user.user_id)


@router.get(
    "/fcm/tokens",
    response_model=List[FCMTokenResponse],
    summary="List my registered FCM tokens",
)
async def list_fcm_tokens(
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(get_current_user),
    tenant_id: str = Depends(get_validated_tenant),
):
    svc = NotificationService(db)
    return await svc.get_user_fcm_tokens(
        tenant_id=tenant_id,
        user_id=current_user.user_id,
    )
