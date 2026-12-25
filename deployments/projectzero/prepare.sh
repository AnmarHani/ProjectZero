#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-only
# Writes the settings files of a new server, with fresh passwords and keys in them.
#   deployments/projectzero/prepare.sh https://desk.example.com 10.0.0.5    the address people open, and that of the load
#                                                                           balancer in front of this server
#   deployments/projectzero/prepare.sh                                      to try it on this computer, at
#                                                                           http://localhost:8080
# Only the load balancer named here is believed when it says which address a visitor comes from. There can be several, or
# a range such as 10.0.0.0/28, in quotes and separated by spaces.
# It never changes files that are there already.
set -eu
umask 077
cd "$(dirname "$0")/../.."

address=${1:-http://localhost:8080}
address=${address%/}
case "$address" in
  http://?* | https://?*) ;;
  *) echo "Give the whole address, for example https://desk.example.com" >&2; exit 2 ;;
esac
balancer=${2:-}
case "$balancer" in
  *[!0-9a-fA-F.:/\ ]* | */0 | */0\ *)
    echo "Give the address of your load balancer, for example 10.0.0.5" >&2; exit 2 ;;
esac
for file in .env apps/api/.env apps/live/.env; do
  [ ! -e "$file" ] || { echo "$file is there already. Nothing was changed." >&2; exit 1; }
done

secret() { LC_ALL=C tr -dc 'A-Za-z0-9' < /dev/urandom | head -c "$1"; }
# set_in <file> <name> <value>: replaces the line of the name, or adds one.
set_in() {
  if grep -q "^$2=" "$1"; then sed -i.old "s|^$2=.*|$2=\"$3\"|" "$1" && rm -f "$1.old"; else echo "$2=\"$3\"" >> "$1"; fi
}

# Without a load balancer the app answers on the port in the address.
port=$(echo "$address" | sed -n 's|^http://[^/:]*:\([0-9]*\)$|\1|p')

cp .env.example .env
grep -v '^#' deployments/projectzero/.env.example | grep '=' | while IFS='=' read -r name value; do set_in .env "$name" "$value"; done
cp apps/api/.env.example apps/api/.env
cp apps/live/.env.example apps/live/.env

# So that "docker compose" alone means this server, without its files and settings named each time.
set_in .env COMPOSE_FILE deployments/projectzero/docker-compose.yml
set_in .env WEB_URL "$address"
set_in .env LISTEN_HTTP_PORT "${port:-80}"
# Without a load balancer nobody else is believed.
set_in .env TRUSTED_PROXIES "${balancer:-127.0.0.1/32}"

database=$(secret 32) queue=$(secret 32) storage_name=$(secret 20) storage_key=$(secret 40) live=$(secret 50)
cache=$(secret 32) cache_live=$(secret 32)
for file in .env apps/api/.env; do
  set_in "$file" POSTGRES_PASSWORD "$database"
  set_in "$file" RABBITMQ_PASSWORD "$queue"
  set_in "$file" AWS_ACCESS_KEY_ID "$storage_name"
  set_in "$file" AWS_SECRET_ACCESS_KEY "$storage_key"
done
set_in .env VALKEY_PASSWORD "$cache"
set_in .env VALKEY_LIVE_PASSWORD "$cache_live"
set_in .env PZ_BACKUP_KEY "$(secret 50)"
set_in apps/api/.env REDIS_URL "redis://:$cache@plane-redis:6379/"
set_in apps/api/.env SECRET_KEY "$(secret 50)"
set_in apps/api/.env WEB_URL "$address"
set_in apps/api/.env CORS_ALLOWED_ORIGINS "$address"
set_in apps/api/.env USE_MINIO 1
set_in apps/api/.env AWS_S3_ENDPOINT_URL http://plane-minio:9000
# Everything answers at the one address, so the parts of the app need no address of their own.
for name in APP_BASE_URL ADMIN_BASE_URL SPACE_BASE_URL; do set_in apps/api/.env "$name" ""; done
set_in apps/api/.env LIVE_BASE_URL http://live:3000

set_in apps/live/.env PORT 3000
set_in apps/live/.env API_BASE_URL http://api:8000
set_in apps/live/.env WEB_BASE_URL "$address"
set_in apps/live/.env LIVE_BASE_URL "$address"
set_in apps/live/.env REDIS_HOST plane-redis
set_in apps/live/.env REDIS_URL "redis://live:$cache_live@plane-redis:6379/"
for file in apps/api/.env apps/live/.env; do set_in "$file" LIVE_SERVER_SECRET_KEY "$live"; done

# The most memory each service may use, from the memory of this server. Together they are more than it has, because they are
# there for the one that runs wild. Where the memory cannot be read, the limits in docker-compose.yml apply.
memory=$(awk '/^MemTotal:/ { print int($2 / 1024) }' "${PZ_MEMINFO:-/proc/meminfo}" 2>/dev/null) || memory=
case "$memory" in
  '' | 0 | *[!0-9]*) limits="The memory of this server could not be read, so the services keep their usual memory limits." ;;
  *)
    # limit <name> <percent of the memory> <at least, in MB>
    limit() {
      most=$((memory * $2 / 100))
      [ "$most" -ge "$3" ] || most=$3
      set_in .env "PZ_MEMORY_$1" "${most}m"
    }
    limit DB 50 2048
    limit API 40 1536
    limit WORKER 40 1536
    limit REDIS 25 1024
    limit LIVE 25 2048
    limit MINIO 25 1024
    limit BACKUP 25 1024
    limit MQ 15 1024
    limit PROXY 10 512
    limit BEAT 10 512
    limit WEB 5 256
    limit ADMIN 5 256
    limits="This server has $memory MB of memory. The most that each service may use is in .env, as PZ_MEMORY_..."
    ;;
esac

cat <<TEXT
The settings are written to .env, apps/api/.env and apps/live/.env. Keep a copy of two lines in a safe place, away from
the backups: SECRET_KEY from apps/api/.env, without which saved passwords cannot be read after a restore, and
PZ_BACKUP_KEY from .env, without which nobody can restore a backup from its copy off this server.

  docker compose up -d --build     starts ProjectZero, the first time takes a while
  docker compose logs api          shows the setup code

Then open $address and enter the code.

$limits
TEXT
[ -n "$balancer" ] || case "$address" in https://*) cat <<TEXT

No load balancer was named, so the app takes all visitors for one and soon limits their sign-ins. Write the address of
yours into TRUSTED_PROXIES in .env before you start.
TEXT
esac
