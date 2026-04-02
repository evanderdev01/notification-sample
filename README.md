# BPM Notification Service

> **A production-ready multi-tenant BPM backend built with FastAPI**

A FastAPI-based Business Process Management (BPM) system with multi-tenant support, real-time WebSocket notifications, and Firebase Cloud Messaging (FCM) push notifications.

---

## Features

| Feature | Description |
|---|---|
| **Multi-Tenant** | Full tenant isolation — every resource is scoped to a tenant |
| **BPM Workflows** | Define, start, and advance business processes through configurable task graphs |
| **WebSocket** | Real-time push notifications delivered to connected clients |
| **FCM Push** | Firebase Cloud Messaging for Android / iOS / Web push notifications |
| **In-App Inbox** | Persistent notification inbox with read / unread state |
| **JWT Auth** | Per-tenant token with role-based access control (admin, manager, hr, finance, …) |
| **Async** | Fully async — FastAPI + SQLAlchemy async + asyncpg |
| **Docker** | One-command startup with `docker compose up` |

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                    FastAPI Application               │
│                                                     │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────┐ │
│  │  REST APIs   │  │  WebSocket   │  │  OpenAPI  │ │
│  │  /api/v1/    │  │  /ws/{...}   │  │   /docs   │ │
│  └──────┬───────┘  └──────┬───────┘  └───────────┘ │
│         │                 │                          │
│  ┌──────▼─────────────────▼──────────────────────┐  │
│  │               Service Layer                   │  │
│  │  TenantService │ BPMService │ NotificationSvc  │  │
│  │                │            │ FCMService       │  │
│  └──────┬─────────────────────┬──────────────────┘  │
│         │                     │                      │
│  ┌──────▼──────┐    ┌─────────▼──────────┐          │
│  │  PostgreSQL │    │  Firebase / Redis  │          │
│  │  (SQLAlch.) │    │  WebSocket Manager │          │
│  └─────────────┘    └────────────────────┘          │
└─────────────────────────────────────────────────────┘
```

---

## Project Structure

```
notification-sample/
├── app/
│   ├── main.py                  # FastAPI app factory & lifespan
│   ├── config/
│   │   ├── settings.py          # Pydantic settings (env-driven)
│   │   └── bpm_config.py        # Process definitions, task types, transitions
│   ├── core/
│   │   ├── database.py          # Async SQLAlchemy engine & session
│   │   ├── security.py          # JWT creation/validation, password hashing
│   │   └── dependencies.py      # FastAPI dependency helpers
│   ├── models/
│   │   ├── tenant.py            # Tenant, TenantUser ORM models
│   │   ├── bpm.py               # ProcessInstance, TaskInstance ORM models
│   │   └── notification.py      # Notification, FCMToken ORM models
│   ├── schemas/
│   │   ├── tenant.py            # Pydantic request/response schemas
│   │   ├── bpm.py
│   │   └── notification.py
│   ├── services/
│   │   ├── tenant_service.py    # Tenant & user CRUD
│   │   ├── bpm_service.py       # Process lifecycle, task transitions
│   │   ├── notification_service.py  # Notification dispatch orchestration
│   │   ├── websocket_manager.py # Connection pool & WS message dispatch
│   │   └── fcm_service.py       # Firebase Admin SDK wrapper
│   └── api/v1/
│       ├── router.py            # Aggregates all sub-routers
│       └── endpoints/
│           ├── auth.py          # POST /auth/token
│           ├── tenants.py       # CRUD /tenants + /tenants/{id}/users
│           ├── bpm.py           # BPM process & task endpoints
│           ├── notifications.py # Send, inbox, FCM token endpoints
│           └── websocket.py     # WS endpoint
├── tests/
│   └── test_api.py
├── .env.example
├── docker-compose.yml
├── Dockerfile
└── requirements.txt
```

---

## Quick Start

### Option A — Docker Compose (recommended)

```bash
# 1. Clone the repo
git clone https://github.com/your-username/notification-sample.git
cd notification-sample

# 2. Copy env file and edit as needed
cp .env.example .env

# 3. (Optional) Add Firebase service account key
cp /path/to/your/firebase-credentials.json ./firebase-credentials.json

# 4. Start everything
docker compose up --build
```

The API will be available at **http://localhost:8000**.  
Interactive docs: **http://localhost:8000/docs**

---

### Option B — Local Development

**Prerequisites:** Python 3.11+, PostgreSQL 14+, Redis 7+

```bash
# Create & activate virtual environment
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS/Linux

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your DB / Firebase credentials

# Run dev server
uvicorn app.main:app --reload --port 8000
```

---

## API Overview

### Authentication

```http
POST /api/v1/auth/token
Content-Type: application/x-www-form-urlencoded

username=user@example.com&password=secret&client_id=tenant-slug
```

Returns a JWT bearer token. Include it in all subsequent requests:
```
Authorization: Bearer <token>
X-Tenant-ID: <tenant_id>
```

### Tenant Management

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/v1/tenants` | Create a tenant |
| `GET` | `/api/v1/tenants` | List all tenants (admin) |
| `GET` | `/api/v1/tenants/{id}` | Get a tenant |
| `PATCH` | `/api/v1/tenants/{id}` | Update a tenant |
| `DELETE` | `/api/v1/tenants/{id}` | Delete a tenant |
| `POST` | `/api/v1/tenants/{id}/users` | Create a user in a tenant |
| `GET` | `/api/v1/tenants/{id}/users` | List users in a tenant |

### BPM Workflows

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v1/bpm/definitions` | List available process templates |
| `POST` | `/api/v1/bpm/processes` | Start a new process instance |
| `GET` | `/api/v1/bpm/processes` | List process instances |
| `GET` | `/api/v1/bpm/processes/{id}` | Get process with tasks |
| `POST` | `/api/v1/bpm/processes/{id}/action` | approve / reject / cancel / complete |
| `GET` | `/api/v1/bpm/tasks/mine` | Get my assigned tasks |
| `POST` | `/api/v1/bpm/tasks/{id}/claim` | Claim an unassigned task |

### Notifications

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/v1/notifications/send` | Send to a single user |
| `POST` | `/api/v1/notifications/broadcast` | Send to multiple users |
| `GET` | `/api/v1/notifications/me` | My notification inbox |
| `POST` | `/api/v1/notifications/me/read` | Mark specific notifications read |
| `POST` | `/api/v1/notifications/me/read-all` | Mark all as read |
| `POST` | `/api/v1/notifications/fcm/register` | Register a device token |
| `DELETE`| `/api/v1/notifications/fcm/deregister` | Remove a device token |
| `GET` | `/api/v1/notifications/fcm/tokens` | List my registered tokens |

### WebSocket

```
WS  /ws/{tenant_id}/{user_id}?token=<jwt>
GET /ws/stats
```

**Client → Server events:**
```json
{ "event": "ping" }
```

**Server → Client events:**
```json
{ "event": "connected",     "data": { "tenant_id": "...", "user_id": "..." } }
{ "event": "notification",  "data": { "id": "...", "title": "...", "body": "..." } }
{ "event": "heartbeat",     "data": { "online_users": ["..."] } }
{ "event": "pong",          "data": {} }
```

---

## Built-in BPM Process Templates

### Leave Approval
```
[Submit Request] → [Manager Review] → (approve) → [HR Approval] → [Notify Result]
                                    → (reject)  → [Notify Result]
```

### Purchase Order
```
[Create Order] → [Budget Check] → [Finance Approval] → (approve) → [Procurement] → [Close]
                                                      → (reject)  → [Close]
```

---

## Firebase FCM Setup

1. Go to [Firebase Console](https://console.firebase.google.com/) → Project Settings → Service Accounts
2. Click **Generate new private key** → download JSON
3. Save as `firebase-credentials.json` in the project root
4. Set `FIREBASE_PROJECT_ID` in `.env`

---

## Running Tests

```bash
pip install aiosqlite pytest-asyncio
pytest tests/ -v
```

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | *(required)* | JWT signing key (min 32 chars) |
| `DATABASE_URL` | `postgresql+asyncpg://...` | Async PostgreSQL DSN |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection URL |
| `FIREBASE_CREDENTIALS_PATH` | `./firebase-credentials.json` | Path to Firebase service account |
| `FIREBASE_PROJECT_ID` | `` | Firebase project ID |
| `BPM_MAX_RETRIES` | `3` | Max task retry attempts |
| `WS_MAX_CONNECTIONS_PER_TENANT` | `100` | WebSocket connection cap per tenant |
| `NOTIFICATION_TTL_DAYS` | `30` | Days before notifications are pruned |

---

## Tech Stack

- **[FastAPI](https://fastapi.tiangolo.com/)** — async web framework
- **[SQLAlchemy 2.0](https://docs.sqlalchemy.org/)** — async ORM
- **[asyncpg](https://github.com/MagicStack/asyncpg)** — PostgreSQL async driver
- **[Pydantic v2](https://docs.pydantic.dev/)** — data validation
- **[python-jose](https://github.com/mpdavis/python-jose)** — JWT
- **[firebase-admin](https://firebase.google.com/docs/admin/setup)** — FCM push notifications
- **[WebSockets](https://websockets.readthedocs.io/)** — real-time comms
- **[PostgreSQL](https://www.postgresql.org/)** — primary database
- **[Redis](https://redis.io/)** — caching / pub-sub (ready for Celery tasks)

---

## License

MIT
