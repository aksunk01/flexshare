#!/usr/bin/env bash
# Stop the FlexShare dev environment. Keeps the postgres data volume
# (pass -v to also wipe it: ./scripts/dev-down.sh -v).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

docker compose down "$@"
