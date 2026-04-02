from fastapi import APIRouter

from app.api.v1.endpoints import auth, tenants, bpm, notifications, websocket

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth.router)
api_router.include_router(tenants.router)
api_router.include_router(bpm.router)
api_router.include_router(notifications.router)
api_router.include_router(websocket.router)
