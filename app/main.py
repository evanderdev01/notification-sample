import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config.settings import settings
from app.core.database import create_tables
from app.api.v1.router import api_router

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up %s v%s [%s]", settings.app_name, settings.app_version, settings.app_env)
    await create_tables()
    logger.info("Database tables created / verified")
    yield
    logger.info("Shutting down %s", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="""
## BPM Notification Service

A multi-tenant **Business Process Management** backend with real-time notifications.

### Features
- **Multi-Tenant Architecture** — tenant isolation at the database level
- **BPM Workflows** — define, start, and manage business processes with task transitions
- **WebSocket Notifications** — real-time push to connected clients
- **FCM Push Notifications** — Firebase Cloud Messaging for mobile / web apps
- **In-App Notifications** — persistent notification inbox with read/unread state
- **JWT Authentication** — per-tenant token with role-based access control

### Quick Start
1. `POST /api/v1/tenants` — create a tenant
2. `POST /api/v1/tenants/{id}/users` — create a user
3. `POST /api/v1/auth/token` — log in and get a JWT
4. `GET /api/v1/bpm/definitions` — browse available process templates
5. `POST /api/v1/bpm/processes` — start a process
6. Connect to `ws://host/ws/{tenant_id}/{user_id}?token=...` for real-time events
    """,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# ── Middleware ────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Global Exception Handlers ─────────────────────────────────────────────────
@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled exception on %s %s", request.method, request.url)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An internal server error occurred."},
    )


# ── Routes ────────────────────────────────────────────────────────────────────
app.include_router(api_router)


@app.get("/", tags=["Health"])
async def root():
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.app_env,
        "status": "ok",
    }


@app.get("/health", tags=["Health"])
async def health():
    return {"status": "healthy"}
