# 📚 Library Management System

A full-stack library management application built with microservices architecture. The system enables book catalog management, member registration, borrowing/returning workflows, automated fine calculation, and role-based access control.

## Architecture Overview

```
┌──────────────────┐       ┌──────────────────────┐       ┌──────────────────────┐
│   Frontend       │       │   Book Service       │       │   Borrow Service     │
│   (Next.js)      │──REST─▶│   (FastAPI)          │◀─gRPC─│   (FastAPI)          │
│   :3000          │       │   :8001 / :50051     │       │   :8002              │
└──────────────────┘       └──────────┬───────────┘       └──────────┬───────────┘
                                      │                              │
                               ┌──────▼──────┐              ┌───────▼───────┐
                               │  PostgreSQL  │              │  PostgreSQL   │
                               │  book_db     │              │  borrow_db    │
                               └─────────────┘              └───────────────┘
                                      │                              │
                               ┌──────▼──────────────────────────────▼──────┐
                               │            Valkey (Redis-compatible)        │
                               │            :6379                            │
                               └────────────────────────────────────────────┘
```

| Component | Technology | Port |
|-----------|-----------|------|
| Frontend | Next.js 16, React 19, TailwindCSS 4 | 3000 |
| Book Service | FastAPI, SQLModel, gRPC server | 8001 (REST), 50051 (gRPC) |
| Borrow Service | FastAPI, SQLModel, gRPC client, Celery | 8002 |
| Database | PostgreSQL 16 | 5433 (host) |
| Cache / Locks | Valkey 8 (Redis-compatible) | 6379 |
| Log Viewer | Dozzle | 9999 |

---

## Getting Started

### Prerequisites

- **Docker Desktop** (with Docker Compose)
- **Node.js** 18+ and **npm**
- **Python 3.11+** (for the admin seed script)
- **psycopg2** and **passlib** Python packages (`pip install psycopg2-binary passlib[bcrypt]`)

### Quick Start

```bash
# Clone the repository
git clone <repo-url> libraryapp
cd libraryapp

# Start everything (Docker services + frontend)
chmod +x start.sh stop.sh
./start.sh
```

The `start.sh` script will:
1. Check prerequisites (Docker, Node.js, npm)
2. Start Docker Desktop if not running (macOS)
3. Install frontend npm dependencies
4. Resolve port conflicts (5433, 6379, 8001, 8002, 50051)
5. Build and start all Docker containers
6. Wait for health checks (Postgres, Valkey)
7. Seed the default admin user
8. Start the Next.js dev server

### Stopping

```bash
./stop.sh
```

This kills the frontend dev server and runs `docker compose down` for backend services.

### Default Admin Credentials

| Email | Password | Role |
|-------|----------|------|
| admin@library.com | admin123 | admin |

---

## Frontend Features

**Tech Stack:** Next.js 16, React 19, TypeScript, TailwindCSS 4, shadcn/ui, TanStack Query, React Hook Form, Zod, Sonner (toasts)

### Pages

| Route | Description | Access |
|-------|-------------|--------|
| `/login` | Login page with indigo/violet gradient theme | Public |
| `/dashboard` | Overview dashboard with stats | All authenticated |
| `/books` | Book catalog with search and pagination | All authenticated |
| `/books/[id]` | Book detail view with borrow action | All authenticated |
| `/books/manage` | Add/edit/delete books (CRUD) | Staff, Admin |
| `/borrows` | Borrow records table with member/book names | Staff, Admin |
| `/members` | Member list and creation | Staff, Admin |
| `/members/[id]` | Member detail with active borrows | Staff, Admin |
| `/profile` | Current user profile | All authenticated |
| `/register` | Register new users (staff/member) | Admin only |

### Key Frontend Features

- **JWT Authentication** with token refresh and secure storage
- **Role-based route guards** (member, staff, admin)
- **Real-time data** via TanStack Query with 30s stale time
- **Member name resolution** in borrow records (not raw UUIDs)
- **Human-readable date formatting** in all toasts and tables
- **Responsive UI** with dark mode support
- **Form validation** with Zod schemas
- **Property-based tests** with fast-check + Vitest

---

## Backend Services

### Book Service (Port 8001)

Manages the book catalog and user authentication. Also runs a **gRPC server** (port 50051) for inter-service communication with the Borrow Service.

**Key Features:**
- JWT-based authentication with account lockout
- Book CRUD with Redis caching (5-min TTL)
- Idempotency middleware for POST requests
- Structured JSON logging with request correlation IDs
- gRPC server for real-time availability checks

### Borrow Service (Port 8002)

Manages borrowing operations, members, fines, and notifications.

**Key Features:**
- Distributed locking via Valkey (prevents double-borrow race conditions)
- Automatic fine calculation ($1/day, max $500/record)
- Fine blocking threshold ($50 prevents new borrows)
- Celery worker + beat for overdue detection and notifications
- gRPC client for book availability verification
- Idempotency middleware for POST requests

### Middleware Stack (both services)

1. **CORS** (outermost) — allows `http://localhost:3000`
2. **Request Correlation** — generates/propagates `X-Request-ID` header
3. **Request Logging** — structured JSON access logs
4. **Idempotency** — deduplicates POST requests (24h TTL)

---

## REST API Endpoints

### Authentication (Book Service — :8001)

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | `/api/v1/auth/login` | Login, returns JWT | Public |
| POST | `/api/v1/auth/register` | Register new user | Admin |
| POST | `/api/v1/auth/refresh` | Refresh JWT token | Authenticated |

### Books (Book Service — :8001)

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/api/v1/books/` | List books (paginated) | Authenticated |
| GET | `/api/v1/books/{book_id}` | Get single book | Authenticated |
| POST | `/api/v1/books/` | Create book | Staff/Admin |
| PATCH | `/api/v1/books/{book_id}` | Update book | Staff/Admin |
| DELETE | `/api/v1/books/{book_id}` | Delete book | Staff/Admin |

### Borrows (Borrow Service — :8002)

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | `/api/v1/borrows/` | Borrow a book | Member/Staff/Admin |
| POST | `/api/v1/borrows/{borrow_id}/return` | Return a book | Member/Staff/Admin |
| GET | `/api/v1/borrows/` | List borrow records (paginated) | Authenticated* |
| GET | `/api/v1/borrows/{borrow_id}` | Get single borrow record | Authenticated |
| GET | `/api/v1/borrows/user/{user_id}` | Get borrows for specific user | Authenticated |

*Members see only their own records; staff/admin see all.

### Members (Borrow Service — :8002)

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | `/api/v1/members/` | Create member | Staff/Admin |
| GET | `/api/v1/members/` | List members (paginated) | Staff/Admin |
| GET | `/api/v1/members/{member_id}` | Get member detail | Staff/Admin |

### Health Checks

| Service | Endpoint |
|---------|----------|
| Book Service | `GET http://localhost:8001/health` |
| Borrow Service | `GET http://localhost:8002/health` |

---

## gRPC Service (Port 50051)

The Book Service exposes a gRPC server used internally by the Borrow Service for real-time book availability operations.

**Proto file:** `backend/proto/book.proto`

```protobuf
service BookAvailabilityService {
  rpc CheckAvailability(BookRequest) returns (AvailabilityResponse);
  rpc DecrementQuantity(BookRequest) returns (QuantityUpdateResponse);
  rpc IncrementQuantity(BookRequest) returns (QuantityUpdateResponse);
}
```

| RPC Method | Description |
|------------|-------------|
| `CheckAvailability` | Check if a book has available copies |
| `DecrementQuantity` | Decrease available quantity by 1 (on borrow) |
| `IncrementQuantity` | Increase available quantity by 1 (on return) |

**Message Types:**

```
BookRequest { string book_id }
AvailabilityResponse { string book_id, int32 available_quantity, bool found }
QuantityUpdateResponse { string book_id, int32 updated_quantity, bool success, string error_message }
```

---

## Swagger / OpenAPI Documentation

Both backend services expose auto-generated interactive API docs:

| Service | Swagger UI | ReDoc |
|---------|-----------|-------|
| Book Service | http://localhost:8001/docs | http://localhost:8001/redoc |
| Borrow Service | http://localhost:8002/docs | http://localhost:8002/redoc |

---

## Database Schemas

### book_db (Book Service)

#### `books` table

| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | Primary Key |
| title | VARCHAR(500) | NOT NULL |
| author | VARCHAR(200) | NOT NULL |
| isbn | VARCHAR(13) | NOT NULL, UNIQUE, INDEXED |
| total_quantity | INTEGER | NOT NULL, 1–10000 |
| available_quantity | INTEGER | NOT NULL, ≥ 0 |
| created_at | TIMESTAMP | NOT NULL |
| updated_at | TIMESTAMP | NOT NULL |

#### `users` table

| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | Primary Key |
| email | VARCHAR(254) | NOT NULL, UNIQUE, INDEXED |
| password_hash | VARCHAR | NOT NULL |
| name | VARCHAR(100) | NOT NULL |
| role | VARCHAR | NOT NULL (admin/staff/member) |
| is_active | BOOLEAN | DEFAULT true |
| created_at | TIMESTAMP | NOT NULL |
| updated_at | TIMESTAMP | NOT NULL |

---

### borrow_db (Borrow Service)

#### `members` table

| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | Primary Key |
| name | VARCHAR(100) | NOT NULL |
| email | VARCHAR(254) | NOT NULL, UNIQUE, INDEXED |
| created_at | TIMESTAMP | NOT NULL |
| updated_at | TIMESTAMP | NOT NULL |

#### `borrow_records` table

| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | Primary Key |
| book_id | UUID | NOT NULL, INDEXED |
| member_id | UUID | NOT NULL, FK → members.id, INDEXED |
| borrow_date | TIMESTAMP | NOT NULL |
| due_date | TIMESTAMP | NOT NULL |
| return_date | TIMESTAMP | NULLABLE |
| fine_amount | DECIMAL | DEFAULT 0.00, ≥ 0 |
| status | VARCHAR | NOT NULL (active/returned/overdue) |
| created_at | TIMESTAMP | NOT NULL |
| updated_at | TIMESTAMP | NOT NULL |

#### `notifications` table

| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | Primary Key |
| member_id | UUID | NOT NULL, FK → members.id, INDEXED |
| borrow_record_id | UUID | NOT NULL, FK → borrow_records.id |
| book_title | VARCHAR | NOT NULL |
| due_date | TIMESTAMP | NOT NULL |
| notification_date | DATE | NOT NULL |
| is_read | BOOLEAN | DEFAULT false |
| created_at | TIMESTAMP | NOT NULL |

**Unique Constraint:** `(borrow_record_id, notification_date)` — one notification per borrow per day.

---

## Configuration

### Environment Variables

Both services use pydantic-settings with these key variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | — | PostgreSQL async connection string |
| `VALKEY_URL` | redis://localhost:6379/0 | Valkey/Redis URL |
| `JWT_SECRET_KEY` | dev-secret-key | JWT signing secret |
| `JWT_ALGORITHM` | HS256 | JWT algorithm |
| `JWT_EXPIRATION_MINUTES` | 60 | Token lifetime |
| `LOG_LEVEL` | INFO | Logging verbosity |
| `GRPC_PORT` | 50051 | gRPC server port (Book Service) |
| `GRPC_BOOK_SERVICE_HOST` | localhost | gRPC target host (Borrow Service) |
| `MAX_CONCURRENT_BORROWS` | 5 | Max active borrows per member |
| `BORROW_DURATION_DAYS` | 14 | Default loan period |
| `FINE_RATE_PER_DAY` | 1.00 | Daily overdue fine (USD) |
| `MAX_FINE_PER_RECORD` | 500.00 | Max fine cap per record |
| `FINE_BLOCKING_THRESHOLD` | 50.00 | Outstanding fines block new borrows |

---

## Log Viewer

Access the Dozzle log viewer at **http://localhost:9999** to view real-time container logs with structured JSON formatting and request correlation IDs.

---

## Running Tests

### Frontend

```bash
cd frontend
npm run test          # Run all tests once
npm run test:watch    # Watch mode
```

### Backend

```bash
cd backend
pytest                # Run all backend tests
pytest --hypothesis-show-statistics  # With PBT stats
```

---

## Project Structure

```
libraryapp/
├── start.sh                    # Full-stack startup script
├── stop.sh                     # Stop all services
├── README.md
├── .gitignore
├── frontend/                   # Next.js 16 application
│   ├── src/
│   │   ├── app/                # Pages (App Router)
│   │   ├── components/         # UI components
│   │   ├── lib/                # Hooks, API clients, auth, utils
│   │   └── types/              # TypeScript interfaces
│   ├── package.json
│   └── tsconfig.json
├── backend/
│   ├── docker-compose.yml      # All services orchestration
│   ├── init-databases.sql      # DB initialization
│   ├── seed_admin.py           # Admin user seeder
│   ├── proto/
│   │   └── book.proto          # gRPC service definition
│   ├── book_service/           # Book & Auth microservice
│   │   ├── api/routes/         # REST endpoints
│   │   ├── models/             # SQLModel ORM models
│   │   ├── services/           # Business logic
│   │   ├── grpc_server/        # gRPC server implementation
│   │   ├── auth/               # JWT, password hashing
│   │   ├── middleware/         # CORS, logging, idempotency
│   │   └── Dockerfile
│   └── borrow_service/         # Borrow & Members microservice
│       ├── api/routes/         # REST endpoints
│       ├── models/             # SQLModel ORM models
│       ├── services/           # Business logic + lock service
│       ├── grpc_client/        # gRPC client to Book Service
│       ├── auth/               # JWT middleware
│       ├── middleware/         # CORS, logging, idempotency
│       ├── tasks/              # Celery tasks (overdue detection)
│       └── Dockerfile
└── .kiro/                      # Spec documents (ignored in git)
```
