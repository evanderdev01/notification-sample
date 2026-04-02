from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, HTTPException, status

from app.core.security import decode_token
from app.services.websocket_manager import ws_manager, handle_websocket_session

router = APIRouter(tags=["WebSocket"])


@router.websocket("/ws/{tenant_id}/{user_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    tenant_id: str,
    user_id: str,
    token: str = Query(..., description="JWT access token"),
):
    """
    Connect to real-time notifications via WebSocket.

    **URL:** `ws://host/ws/{tenant_id}/{user_id}?token=<jwt>`

    Once connected, the server pushes:
    - `connected` — initial ACK with your identity
    - `notification` — when a notification is dispatched to you
    - `heartbeat` — periodic ping with online user list

    The client can send:
    - `{"event": "ping"}` — keep-alive ping (server replies with `pong`)
    """
    # Validate token before accepting the WS
    try:
        payload = decode_token(token)
        token_user_id = payload.get("sub")
        token_tenant_id = payload.get("tenant_id")
    except HTTPException:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    # Verify identity matches path params
    if token_user_id != user_id or token_tenant_id != tenant_id:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await handle_websocket_session(websocket, tenant_id, user_id)


@router.get(
    "/ws/stats",
    summary="WebSocket connection statistics",
    tags=["WebSocket"],
)
async def ws_stats():
    return {
        "total_connections": ws_manager.total_connections,
    }
