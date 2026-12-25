#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-only
# Run inside the load container only. The two trials get separate disposable stacks.
set -eu
[ "${PZ_SYNTHETIC_LOAD:-}" = yes ] && [ "${DJANGO_SETTINGS_MODULE:-}" = load_settings ] || exit 2
server=development
case "$1" in
  dashboard-asgi) gate=dashboard; server=asgi ;;
  on|off|smoke|dashboard|dashboard-smoke) gate="$1" ;;
  *) echo "Choose on, off, smoke, dashboard, dashboard-asgi or dashboard-smoke." >&2; exit 2 ;;
esac
shift
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
python manage.py migrate --noinput --verbosity 0
if [ "$gate" = dashboard-smoke ]; then
  python manage.py pz_load_seed --yes --people 15 --projects 10 --items 200 --signed-in 1 --dashboard --sessions /tmp/load.json
  set -- --smoke
elif [ "$gate" = dashboard ]; then
  python manage.py pz_load_seed --yes --people 250 --projects 40 --items 100000 --dashboard --sessions /tmp/load.json
elif [ "$gate" = smoke ]; then
  python manage.py pz_load_seed --yes --people 5 --projects 3 --items 200 --signed-in 1 --sessions /tmp/load.json
  set -- --sessions 1 --smoke
  gate=on
else
  python manage.py pz_load_seed --yes --people 250 --projects 40 --items 100000 --sessions /tmp/load.json
fi
if [ "$gate" = off ]; then
  # This local copy exists only in this ephemeral container. The server never listens outside its own loopback.
  cat >/tmp/load_without_gate.py <<'PY'
from load_settings import *
from projectzero.settings import ROUTE_GATE
MIDDLEWARE = [entry for entry in MIDDLEWARE if entry != ROUTE_GATE]
PY
  export PYTHONPATH="/tmp:$PYTHONPATH" DJANGO_SETTINGS_MODULE=load_without_gate
fi
if [ "$server" = asgi ]; then
  # Match the two API workers in the deployment profile, using the Uvicorn launcher available in the test image.
  python -m uvicorn plane.asgi:application --host 127.0.0.1 --port 8765 --workers 2 --lifespan off --no-access-log >/tmp/server.log 2>&1 &
else
  python manage.py runserver 127.0.0.1:8765 --noreload --nostatic >/tmp/server.log 2>&1 &
fi
worker=$!
trap 'kill "$worker" 2>/dev/null || true' EXIT
python - <<'PY'
import socket
import time
for _ in range(120):
    try:
        with socket.create_connection(("127.0.0.1", 8765), timeout=1):
            break
    except OSError:
        time.sleep(0.5)
else:
    from pathlib import Path
    print(Path("/tmp/server.log").read_text()[-3000:])
    raise SystemExit("The isolated API did not start.")
PY
if [ "$gate" = dashboard ] || [ "$gate" = dashboard-smoke ]; then
  # A timeout on a background endpoint still leaves useful plans for the cards that completed.
  status=0
  python /load/dashboard_replay.py "$@" || status=$?
  if [ -s /results/dashboard.json ]; then
    python /load/dashboard_plans.py >/results/dashboard-plans.txt
  fi
  exit "$status"
fi
python /load/load_replay.py --base-url http://127.0.0.1:8765 --sessions 50 --minutes 5 \
    --plan /tmp/load.json --gate "$gate" --json "/results/$gate.json" "$@"
