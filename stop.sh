#!/usr/bin/env bash
set -euo pipefail

# Library Management System — Stop All Services

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$SCRIPT_DIR/backend"

GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m'

info() { echo -e "${BLUE}[INFO]${NC} $1"; }
success() { echo -e "${GREEN}[OK]${NC} $1"; }

# --- Stop frontend (Next.js dev server) ---
info "Stopping frontend dev server (port 3000)..."
lsof -ti :3000 2>/dev/null | xargs -r kill -9 2>/dev/null || true
success "Frontend stopped"

# --- Stop backend Docker containers ---
info "Stopping backend Docker containers..."
cd "$BACKEND_DIR"
docker compose down
success "Backend containers stopped"

echo ""
echo "All services stopped."
