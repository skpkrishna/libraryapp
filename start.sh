#!/usr/bin/env bash
set -euo pipefail

# Library Management System — Full Stack Startup Script
# Installs dependencies, starts Docker services, and launches the frontend.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$SCRIPT_DIR/backend"
FRONTEND_DIR="$SCRIPT_DIR/frontend"

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m'

info() { echo -e "${BLUE}[INFO]${NC} $1"; }
success() { echo -e "${GREEN}[OK]${NC} $1"; }
warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }

# --- Pre-flight checks ---
info "Checking prerequisites..."

if ! command -v docker &>/dev/null; then
  echo "Error: docker is not installed." >&2
  exit 1
fi

# Ensure Docker daemon is running (macOS Docker Desktop)
if ! docker info &>/dev/null; then
  warn "Docker daemon is not running. Attempting to start Docker Desktop..."
  open -a Docker
  info "Waiting for Docker daemon to be ready..."
  DOCKER_WAIT=0
  while ! docker info &>/dev/null; do
    sleep 2
    DOCKER_WAIT=$((DOCKER_WAIT + 2))
    if [ $DOCKER_WAIT -ge 60 ]; then
      echo "Error: Docker daemon did not start within 60 seconds." >&2
      echo "Please start Docker Desktop manually and try again." >&2
      exit 1
    fi
  done
  success "Docker daemon is ready"
fi

if ! command -v node &>/dev/null; then
  echo "Error: node is not installed." >&2
  exit 1
fi

if ! command -v npm &>/dev/null; then
  echo "Error: npm is not installed." >&2
  exit 1
fi

success "Prerequisites satisfied (docker, node, npm)"

# --- Frontend: Install dependencies ---
info "Installing frontend dependencies..."
cd "$FRONTEND_DIR"
npm install --silent
success "Frontend dependencies installed"

# --- Backend: Build and start Docker containers ---
info "Checking for port conflicts..."

# Free up ports used by Docker services if occupied by local processes
for PORT in 5433 6379 8001 8002 50051; do
  PID=$(lsof -ti :$PORT 2>/dev/null || true)
  if [ -n "$PID" ]; then
    warn "Port $PORT is in use (PID $PID). Stopping it..."
    kill -9 $PID 2>/dev/null || true
    sleep 1
  fi
done

info "Building and starting backend services (Postgres, Valkey, Book Service, Borrow Service, Celery)..."
cd "$BACKEND_DIR"
docker compose up --build -d
success "Backend containers started"

# --- Wait for services to be healthy ---
info "Waiting for backend services to be healthy..."

MAX_WAIT=60
ELAPSED=0
while [ $ELAPSED -lt $MAX_WAIT ]; do
  HEALTHY=$(docker compose ps --format json 2>/dev/null | grep -c '"healthy"' || true)
  TOTAL_HEALTH=$(docker compose ps --format json 2>/dev/null | grep -c '"health"' || true)

  # Check if postgres and valkey are healthy (they have healthchecks)
  if docker compose ps postgres 2>/dev/null | grep -q "healthy" && \
     docker compose ps valkey 2>/dev/null | grep -q "healthy"; then
    break
  fi

  sleep 2
  ELAPSED=$((ELAPSED + 2))
done

if [ $ELAPSED -ge $MAX_WAIT ]; then
  warn "Timed out waiting for services. Check: docker compose -f $BACKEND_DIR/docker-compose.yml ps"
else
  success "Backend services are healthy"
fi

# --- Seed admin user ---
info "Seeding default admin user..."
cd "$BACKEND_DIR"
if python3 seed_admin.py 2>&1; then
  success "Admin user seeded"
else
  warn "Seed script failed (non-blocking). You may need to seed manually."
fi

# --- Start frontend dev server ---
info "Starting frontend dev server on http://localhost:3000 ..."
cd "$FRONTEND_DIR"
npm run dev &
FRONTEND_PID=$!

# --- Summary ---
echo ""
echo "==========================================="
echo " Library Management System is running"
echo "==========================================="
echo ""
echo " Frontend:       http://localhost:3000"
echo " Book Service:   http://localhost:8001"
echo " Borrow Service: http://localhost:8002"
echo " PostgreSQL:     localhost:5433"
echo " Valkey:         localhost:6379"
echo " gRPC (Books):   localhost:50051"
echo ""
echo " To stop everything:"
echo "   kill $FRONTEND_PID            # stop frontend"
echo "   cd $BACKEND_DIR && docker compose down  # stop backend"
echo ""
echo "==========================================="

# Keep script running until frontend exits
wait $FRONTEND_PID
