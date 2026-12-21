#!/usr/bin/env bash
# Start the FlexShare dev environment (postgres, backend, frontend).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

docker compose up -d --build

echo
echo "Frontend: http://localhost:3000"
echo "Backend:  http://localhost:8001"
echo
echo "First run on a fresh database? Seed it with:"
echo "  docker compose exec backend python -m app.seed"
