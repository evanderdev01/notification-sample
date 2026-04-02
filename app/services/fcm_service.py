import logging
from typing import Optional, List
from pathlib import Path

logger = logging.getLogger(__name__)

try:
    import firebase_admin
    from firebase_admin import credentials, messaging

    _FIREBASE_AVAILABLE = True
except ImportError:
    _FIREBASE_AVAILABLE = False
    logger.warning("firebase-admin not installed; FCM features will be disabled.")


class FCMService:
    """
    Firebase Cloud Messaging service.

    Initializes the Firebase Admin SDK once and exposes helpers to send
    single-device and multi-device push notifications.
    """

    _initialized: bool = False

    def __init__(self, credentials_path: str, project_id: str):
        self._credentials_path = credentials_path
        self._project_id = project_id
        self._initialize()

    def _initialize(self) -> None:
        if not _FIREBASE_AVAILABLE:
            return
        if FCMService._initialized:
            return
        cred_path = Path(self._credentials_path)
        if not cred_path.exists():
            logger.warning(
                "Firebase credentials file not found at '%s'. FCM disabled.",
                self._credentials_path,
            )
            return
        try:
            cred = credentials.Certificate(str(cred_path))
            firebase_admin.initialize_app(cred, {"projectId": self._project_id})
            FCMService._initialized = True
            logger.info("Firebase Admin SDK initialized (project=%s)", self._project_id)
        except Exception as exc:
            logger.error("Failed to initialize Firebase Admin SDK: %s", exc)

    # ── Single Token ──────────────────────────────────────────────────────────

    def send_notification(
        self,
        token: str,
        title: str,
        body: str,
        data: Optional[dict] = None,
        image_url: Optional[str] = None,
    ) -> Optional[str]:
        """
        Send a push notification to a single device token.
        Returns the FCM message-ID on success, None on failure.
        """
        if not _FIREBASE_AVAILABLE or not FCMService._initialized:
            logger.debug("FCM not available — skipping push to token %s…%s", token[:8], token[-4:])
            return None

        notification = messaging.Notification(title=title, body=body, image=image_url)
        message = messaging.Message(
            notification=notification,
            data={k: str(v) for k, v in (data or {}).items()},
            token=token,
            android=messaging.AndroidConfig(
                priority="high",
                notification=messaging.AndroidNotification(
                    title=title,
                    body=body,
                    sound="default",
                ),
            ),
            apns=messaging.APNSConfig(
                payload=messaging.APNSPayload(
                    aps=messaging.Aps(sound="default", badge=1),
                ),
            ),
        )
        try:
            message_id = messaging.send(message)
            logger.info("FCM sent (token=…%s) message_id=%s", token[-6:], message_id)
            return message_id
        except Exception as exc:
            logger.error("FCM send failed (token=…%s): %s", token[-6:], exc)
            return None

    # ── Multiple Tokens (Multicast) ───────────────────────────────────────────

    def send_multicast(
        self,
        tokens: List[str],
        title: str,
        body: str,
        data: Optional[dict] = None,
        image_url: Optional[str] = None,
    ) -> dict:
        """
        Send to multiple device tokens (max 500 per call — FCM limit).
        Returns a summary dict: {success_count, failure_count, failed_tokens}.
        """
        if not _FIREBASE_AVAILABLE or not FCMService._initialized or not tokens:
            return {"success_count": 0, "failure_count": len(tokens), "failed_tokens": tokens}

        tokens = tokens[:500]  # FCM hard limit
        notification = messaging.Notification(title=title, body=body, image=image_url)
        multicast_msg = messaging.MulticastMessage(
            notification=notification,
            data={k: str(v) for k, v in (data or {}).items()},
            tokens=tokens,
            android=messaging.AndroidConfig(priority="high"),
        )

        try:
            response = messaging.send_each_for_multicast(multicast_msg)
            failed_tokens = [
                tokens[i]
                for i, resp in enumerate(response.responses)
                if not resp.success
            ]
            logger.info(
                "FCM multicast: success=%d failure=%d",
                response.success_count,
                response.failure_count,
            )
            return {
                "success_count": response.success_count,
                "failure_count": response.failure_count,
                "failed_tokens": failed_tokens,
            }
        except Exception as exc:
            logger.error("FCM multicast error: %s", exc)
            return {"success_count": 0, "failure_count": len(tokens), "failed_tokens": tokens}

    # ── Topic Messaging ───────────────────────────────────────────────────────

    def send_to_topic(
        self,
        topic: str,
        title: str,
        body: str,
        data: Optional[dict] = None,
    ) -> Optional[str]:
        """Send a notification to all devices subscribed to a topic."""
        if not _FIREBASE_AVAILABLE or not FCMService._initialized:
            return None

        message = messaging.Message(
            notification=messaging.Notification(title=title, body=body),
            data={k: str(v) for k, v in (data or {}).items()},
            topic=topic,
        )
        try:
            message_id = messaging.send(message)
            logger.info("FCM topic '%s' sent message_id=%s", topic, message_id)
            return message_id
        except Exception as exc:
            logger.error("FCM topic send error: %s", exc)
            return None

    def subscribe_to_topic(self, tokens: List[str], topic: str) -> dict:
        if not _FIREBASE_AVAILABLE or not FCMService._initialized:
            return {"success_count": 0, "failure_count": len(tokens)}
        try:
            response = messaging.subscribe_to_topic(tokens, topic)
            return {
                "success_count": response.success_count,
                "failure_count": response.failure_count,
            }
        except Exception as exc:
            logger.error("FCM subscribe error: %s", exc)
            return {"success_count": 0, "failure_count": len(tokens)}

    def unsubscribe_from_topic(self, tokens: List[str], topic: str) -> dict:
        if not _FIREBASE_AVAILABLE or not FCMService._initialized:
            return {"success_count": 0, "failure_count": len(tokens)}
        try:
            response = messaging.unsubscribe_from_topic(tokens, topic)
            return {
                "success_count": response.success_count,
                "failure_count": response.failure_count,
            }
        except Exception as exc:
            logger.error("FCM unsubscribe error: %s", exc)
            return {"success_count": 0, "failure_count": len(tokens)}
