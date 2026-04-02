import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Dict, Set, Optional
from fastapi import WebSocket, WebSocketDisconnect

from app.config.settings import settings

logger = logging.getLogger(__name__)


class ConnectionManager:
    """
    Manages WebSocket connections per tenant and per user.
    Supports broadcasting to all users in a tenant or targeting a specific user.
    """

    def __init__(self):
        # { tenant_id: { user_id: set[WebSocket] } }
        self._connections: Dict[str, Dict[str, Set[WebSocket]]] = {}
        self._lock = asyncio.Lock()

    @property
    def total_connections(self) -> int:
        return sum(
            len(sockets)
            for tenant in self._connections.values()
            for sockets in tenant.values()
        )

    def _tenant_connections_count(self, tenant_id: str) -> int:
        return sum(
            len(sockets)
            for sockets in self._connections.get(tenant_id, {}).values()
        )

    async def connect(
        self,
        websocket: WebSocket,
        tenant_id: str,
        user_id: str,
    ) -> bool:
        async with self._lock:
            tenant_count = self._tenant_connections_count(tenant_id)
            if tenant_count >= settings.ws_max_connections_per_tenant:
                await websocket.close(code=1008, reason="Max connections per tenant reached")
                return False

            if tenant_id not in self._connections:
                self._connections[tenant_id] = {}
            if user_id not in self._connections[tenant_id]:
                self._connections[tenant_id][user_id] = set()

            self._connections[tenant_id][user_id].add(websocket)
            logger.info(
                "WS connected: tenant=%s user=%s (tenant_total=%d)",
                tenant_id,
                user_id,
                tenant_count + 1,
            )
            return True

    async def disconnect(
        self,
        websocket: WebSocket,
        tenant_id: str,
        user_id: str,
    ) -> None:
        async with self._lock:
            tenant_sockets = self._connections.get(tenant_id, {})
            user_sockets = tenant_sockets.get(user_id, set())
            user_sockets.discard(websocket)
            if not user_sockets:
                tenant_sockets.pop(user_id, None)
            if not tenant_sockets:
                self._connections.pop(tenant_id, None)
        logger.info("WS disconnected: tenant=%s user=%s", tenant_id, user_id)

    async def send_to_user(
        self,
        tenant_id: str,
        user_id: str,
        payload: dict,
    ) -> int:
        """Send message to all sockets of a specific user. Returns send count."""
        sockets = (
            self._connections.get(tenant_id, {}).get(user_id, set()).copy()
        )
        sent = 0
        dead: Set[WebSocket] = set()
        message = json.dumps(payload, default=str)
        for ws in sockets:
            try:
                await ws.send_text(message)
                sent += 1
            except Exception:
                dead.add(ws)
        for ws in dead:
            await self.disconnect(ws, tenant_id, user_id)
        return sent

    async def broadcast_to_tenant(
        self,
        tenant_id: str,
        payload: dict,
        exclude_user_id: Optional[str] = None,
    ) -> int:
        """Broadcast a message to every connected user in a tenant."""
        tenant_sockets = self._connections.get(tenant_id, {})
        sent = 0
        for user_id, sockets in list(tenant_sockets.items()):
            if user_id == exclude_user_id:
                continue
            sent += await self.send_to_user(tenant_id, user_id, payload)
        return sent

    def is_user_online(self, tenant_id: str, user_id: str) -> bool:
        return bool(self._connections.get(tenant_id, {}).get(user_id))

    def online_users(self, tenant_id: str) -> list:
        return list(self._connections.get(tenant_id, {}).keys())


# Global singleton
ws_manager = ConnectionManager()


async def handle_websocket_session(
    websocket: WebSocket,
    tenant_id: str,
    user_id: str,
) -> None:
    """Lifecycle handler for a WebSocket connection session."""
    await websocket.accept()
    connected = await ws_manager.connect(websocket, tenant_id, user_id)
    if not connected:
        return

    # Send an acknowledgment
    ack = {
        "event": "connected",
        "data": {
            "tenant_id": tenant_id,
            "user_id": user_id,
            "message": "WebSocket connection established",
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    await websocket.send_text(json.dumps(ack))

    try:
        while True:
            # Keep connection alive; receive pings from client
            try:
                raw = await asyncio.wait_for(
                    websocket.receive_text(),
                    timeout=float(settings.ws_heartbeat_interval),
                )
                data = json.loads(raw)
                event = data.get("event", "")
                if event == "ping":
                    pong = {
                        "event": "pong",
                        "data": {},
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                    await websocket.send_text(json.dumps(pong))
            except asyncio.TimeoutError:
                # Send server-side heartbeat
                heartbeat = {
                    "event": "heartbeat",
                    "data": {"online_users": ws_manager.online_users(tenant_id)},
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                await websocket.send_text(json.dumps(heartbeat))
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.exception("WebSocket error for user=%s: %s", user_id, exc)
    finally:
        await ws_manager.disconnect(websocket, tenant_id, user_id)
