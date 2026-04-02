import logging
from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException

from app.models.notification import Notification, FCMToken, NotificationChannel
from app.schemas.notification import NotificationCreate, NotificationBroadcast, FCMTokenRegister
from app.services.websocket_manager import ws_manager
from app.services.fcm_service import FCMService
from app.config.settings import settings

logger = logging.getLogger(__name__)

# Module-level FCM service singleton
_fcm_service: Optional[FCMService] = None


def get_fcm_service() -> FCMService:
    global _fcm_service
    if _fcm_service is None:
        _fcm_service = FCMService(
            credentials_path=settings.firebase_credentials_path,
            project_id=settings.firebase_project_id,
        )
    return _fcm_service


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class NotificationService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.fcm = get_fcm_service()

    # ── Send a Notification ───────────────────────────────────────────────────

    async def send(
        self,
        tenant_id: str,
        data: NotificationCreate,
        sender_id: Optional[str] = None,
    ) -> Notification:
        notification = Notification(
            tenant_id=tenant_id,
            recipient_id=data.recipient_id,
            sender_id=sender_id,
            title=data.title,
            body=data.body,
            notification_type=data.notification_type,
            channel=data.channel,
            reference_type=data.reference_type,
            reference_id=data.reference_id,
            extra_data=data.extra_data,
        )
        self.db.add(notification)
        await self.db.flush()

        payload = self._build_ws_payload(notification)

        # WebSocket delivery
        if data.channel in (NotificationChannel.WEBSOCKET, NotificationChannel.ALL, NotificationChannel.IN_APP):
            sent = await ws_manager.send_to_user(
                tenant_id=tenant_id,
                user_id=data.recipient_id,
                payload=payload,
            )
            if sent > 0:
                notification.is_sent = True
                notification.sent_at = utcnow()

        # FCM delivery
        if data.channel in (NotificationChannel.FCM, NotificationChannel.ALL):
            await self._send_fcm(
                tenant_id=tenant_id,
                user_id=data.recipient_id,
                title=data.title,
                body=data.body,
                extra=data.extra_data,
                notification=notification,
            )

        await self.db.commit()
        await self.db.refresh(notification)
        return notification

    async def broadcast(
        self,
        tenant_id: str,
        data: NotificationBroadcast,
        sender_id: Optional[str] = None,
    ) -> List[Notification]:
        results: List[Notification] = []
        unique_recipients = list(dict.fromkeys(data.recipient_ids))
        for recipient_id in unique_recipients:
            individual = NotificationCreate(
                recipient_id=recipient_id,
                title=data.title,
                body=data.body,
                notification_type=data.notification_type,
                channel=data.channel,
                extra_data=data.extra_data,
            )
            notif = await self.send(tenant_id, individual, sender_id)
            results.append(notif)
        return results

    # ── Query ─────────────────────────────────────────────────────────────────

    async def list_for_user(
        self,
        tenant_id: str,
        user_id: str,
        unread_only: bool = False,
        page: int = 1,
        page_size: int = 20,
    ) -> List[Notification]:
        query = select(Notification).where(
            Notification.tenant_id == tenant_id,
            Notification.recipient_id == user_id,
        )
        if unread_only:
            query = query.where(Notification.is_read == False)  # noqa: E712
        query = (
            query.order_by(Notification.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def mark_read(
        self,
        tenant_id: str,
        user_id: str,
        notification_ids: List[str],
    ) -> int:
        result = await self.db.execute(
            update(Notification)
            .where(
                Notification.tenant_id == tenant_id,
                Notification.recipient_id == user_id,
                Notification.id.in_(notification_ids),
                Notification.is_read == False,  # noqa: E712
            )
            .values(is_read=True, read_at=utcnow())
        )
        await self.db.commit()
        return result.rowcount

    async def mark_all_read(self, tenant_id: str, user_id: str) -> int:
        result = await self.db.execute(
            update(Notification)
            .where(
                Notification.tenant_id == tenant_id,
                Notification.recipient_id == user_id,
                Notification.is_read == False,  # noqa: E712
            )
            .values(is_read=True, read_at=utcnow())
        )
        await self.db.commit()
        return result.rowcount

    # ── FCM Token Management ──────────────────────────────────────────────────

    async def register_fcm_token(
        self,
        tenant_id: str,
        user_id: str,
        data: FCMTokenRegister,
    ) -> FCMToken:
        # Deactivate old tokens for this device if same token
        existing = await self.db.execute(
            select(FCMToken).where(FCMToken.token == data.token)
        )
        existing_token = existing.scalar_one_or_none()
        if existing_token:
            existing_token.user_id = user_id
            existing_token.tenant_id = tenant_id
            existing_token.is_active = True
            existing_token.last_used_at = utcnow()
            await self.db.commit()
            await self.db.refresh(existing_token)
            return existing_token

        token = FCMToken(
            tenant_id=tenant_id,
            user_id=user_id,
            token=data.token,
            device_type=data.device_type,
            device_name=data.device_name,
        )
        self.db.add(token)
        await self.db.commit()
        await self.db.refresh(token)
        return token

    async def deactivate_fcm_token(self, token_value: str, user_id: str) -> None:
        result = await self.db.execute(
            select(FCMToken).where(
                FCMToken.token == token_value,
                FCMToken.user_id == user_id,
            )
        )
        token = result.scalar_one_or_none()
        if not token:
            raise HTTPException(status_code=404, detail="FCM token not found")
        token.is_active = False
        await self.db.commit()

    async def get_user_fcm_tokens(self, tenant_id: str, user_id: str) -> List[FCMToken]:
        result = await self.db.execute(
            select(FCMToken).where(
                FCMToken.tenant_id == tenant_id,
                FCMToken.user_id == user_id,
                FCMToken.is_active == True,  # noqa: E712
            )
        )
        return list(result.scalars().all())

    # ── Private Helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _build_ws_payload(notification: Notification) -> dict:
        return {
            "event": "notification",
            "data": {
                "id": notification.id,
                "title": notification.title,
                "body": notification.body,
                "type": notification.notification_type,
                "reference_type": notification.reference_type,
                "reference_id": notification.reference_id,
                "extra_data": notification.extra_data,
            },
            "timestamp": utcnow().isoformat(),
        }

    async def _send_fcm(
        self,
        tenant_id: str,
        user_id: str,
        title: str,
        body: str,
        extra: dict,
        notification: Notification,
    ) -> None:
        tokens_result = await self.db.execute(
            select(FCMToken).where(
                FCMToken.tenant_id == tenant_id,
                FCMToken.user_id == user_id,
                FCMToken.is_active == True,  # noqa: E712
            )
        )
        tokens = [t.token for t in tokens_result.scalars().all()]
        if not tokens:
            return

        result = self.fcm.send_multicast(
            tokens=tokens,
            title=title,
            body=body,
            data={"notification_id": notification.id, **extra},
        )
        if result["success_count"] > 0:
            notification.is_sent = True
            notification.sent_at = utcnow()

        # Deactivate tokens that permanently failed
        if result["failed_tokens"]:
            await self.db.execute(
                update(FCMToken)
                .where(FCMToken.token.in_(result["failed_tokens"]))
                .values(is_active=False)
            )
