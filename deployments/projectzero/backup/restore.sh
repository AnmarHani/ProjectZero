#!/bin/bash
# SPDX-License-Identifier: AGPL-3.0-only
# Put a backup back and start ProjectZero. Run it on the server itself, not in a container:
#   deployments/projectzero/backup/restore.sh <backup folder> [--replace]
# The backup folder is the name of a dated folder on this server, such as 2026-12-17_020000, the path of one on the
# mounted share, or the s3:// address of one. A database that already has people in it is replaced only with --replace.
set -euo pipefail
cd "$(dirname "$0")/.."
# "deployments/projectzero", or "releases/1.0.0" on a server without the source code.
folder=$(basename "$(dirname "$PWD")")/$(basename "$PWD")
cd ../..

# The settings can name more files, with changes of your own.
files=$(sed -n 's/^COMPOSE_FILE=//p' .env | tail -n 1 | tr -d "\"'")
dc() { COMPOSE_FILE=${files:-$folder/docker-compose.yml} docker compose --env-file .env "$@"; }
inside() { dc run --rm -T backup restore-inside.sh "$@"; }

case "$#,${1:-},${2:-}" in
  0,* | *,-*,* | [3-9]*) sed -n '3,6s/^# \{0,1\}//p' "$0" >&2; exit 2 ;;
esac

inside --check "$@"

# Nothing may write to the database while it is being replaced.
dc stop api worker beat-worker migrator
inside "$@" || {
  echo "The restore did not finish, and the database is as it was. ProjectZero is stopped. To start it again as it was:" >&2
  echo "  cd $PWD && COMPOSE_FILE=${files:-$folder/docker-compose.yml} docker compose up -d" >&2
  exit 1
}
dc up -d
