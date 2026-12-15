#!/bin/sh
set -eu
cd "$(dirname "$0")"
if command -v colima >/dev/null 2>&1; then
    colima status >/dev/null 2>&1 || colima start
    export BUILDX_CONFIG="${BUILDX_CONFIG:-$HOME/.colima/recall-buildx}"
    exec docker --context colima compose up -d --build --wait
fi
exec docker compose up -d --build --wait
