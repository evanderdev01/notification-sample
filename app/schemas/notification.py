from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field
from app.models.notification import NotificationType, NotificationChannel


# ── Notification Schemas ──────────────────────────────────────────────────────

class NotificationCreate(BaseModel):
    recipient_id: str
    title: str = Field(..., min_length=1, max_length=255)
    body: str = Field(..., min_length=1)
    notification_type: NotificationType = NotificationType.INFO
    channel: NotificationChannel = NotificationChannel.ALL
    reference_type: Optional[str] = None
    reference_id: Optional[str] = None
    extra_data: Dict[str, Any] = Field(default_factory=dict)


class NotificationBroadcast(BaseModel):
    recipient_ids: List[str] = Field(..., min_length=1)
    title: str = Field(..., min_length=1, max_length=255)
    body: str = Field(..., min_length=1)
    notification_type: NotificationType = NotificationType.INFO
    channel: NotificationChannel = NotificationChannel.ALL
    extra_data: Dict[str, Any] = Field(default_factory=dict)


class NotificationResponse(BaseModel):
    id: str
    tenant_id: str
    recipient_id: str
    sender_id: Optional[str]
    title: str
    body: str
    notification_type: NotificationType
    channel: NotificationChannel
    is_read: bool
    is_sent: bool
    sent_at: Optional[datetime]
    read_at: Optional[datetime]
    reference_type: Optional[str]
    reference_id: Optional[str]
    extra_data: Dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}


class NotificationMarkRead(BaseModel):
    notification_ids: List[str]


# ── FCM Token Schemas ─────────────────────────────────────────────────────────

class FCMTokenRegister(BaseModel):
    token: str = Field(..., min_length=10)
    device_type: str = Field(default="unknown", description="android | ios | web | unknown")
    device_name: Optional[str] = None


class FCMTokenResponse(BaseModel):
    id: str
    tenant_id: str
    user_id: str
    device_type: str
    device_name: Optional[str]
    is_active: bool
    last_used_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


# ── WebSocket Message Schemas ─────────────────────────────────────────────────

class WSMessage(BaseModel):
    event: str
    data: Dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class WSConnectAck(BaseModel):
    status: str = "connected"
    tenant_id: str
    user_id: str
    message: str = "WebSocket connection established"
