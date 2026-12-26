#!/bin/bash
# SPDX-License-Identifier: AGPL-3.0-only
# Try installing, updating and going back on a small server of its own, with made-up releases. About 25 minutes.
#   deployments/projectzero/test/update.sh
# It needs the images projectzero-api, -web, -admin, -live, -proxy, -backup and -updater, and builds the made-up versions
# from them with one more layer. It needs 3 GB of memory. PZ_TEST_IMAGES names images that begin with something else.
set -euo pipefail
source=$(cd "$(dirname "$0")/.." && pwd)
project=${PZ_TEST_PROJECT:-projectzero-test-update}
! docker volume inspect "${project}_pgdata" >/dev/null 2>&1 || { echo "There is a server named $project already." >&2; exit 2; }
made=${PZ_TEST_IMAGES:-projectzero}
port=${PZ_TEST_PORT:-18606}
subnet=${STACK_SUBNET:-172.30.172.0/24}
unset COMPOSE_FILE COMPOSE_PROJECT_NAME STACK_SUBNET

work=$(mktemp -d "${TMPDIR:-/tmp}/$project.XXXXXX")
home=$work/server
gateway=$(docker network inspect bridge -f '{{(index .IPAM.Config 0).Gateway}}')
registry=127.0.0.1:$((port + 1))
PZ_IMAGES=$registry/$project

clean_up() {
  [ -z "${pages:-}" ] || kill "$pages" 2>/dev/null || true
  if [ -n "${PZ_KEEP:-}" ]; then echo "Everything stays in $work"; return; fi
  docker rm -f "$project-update" "$project-registry" >/dev/null 2>&1 || true
  docker ps -aq --filter "label=com.docker.compose.project=$project" | xargs -r docker rm -fv >/dev/null 2>&1 || true
  docker volume ls -q --filter "label=com.docker.compose.project=$project" | xargs -r docker volume rm >/dev/null 2>&1 || true
  docker network ls -q --filter "label=com.docker.compose.project=$project" | xargs -r docker network rm >/dev/null 2>&1 || true
  docker images --format '{{.Repository}}:{{.Tag}}' | grep -E "^($PZ_IMAGES/|$project-api:)" | xargs -r docker rmi -f >/dev/null 2>&1 || true
  # The service "updater" writes as root.
  docker run --rm -v "$work:/work" --entrypoint sh "$made-updater" -c 'rm -rf /work/*' >/dev/null 2>&1 || true
  rm -rf "${work:?}"
}
trap clean_up EXIT

failures=0
check() { # <what is expected> <command that is true when it holds>
  if "${@:2}"; then echo "ok    $1"; else
    echo "WRONG $1"
    failures=$((failures + 1))
    [ ! -e "$home/state/update.log" ] || tail -n 25 "$home/state/update.log" | sed 's/^/      > /'
  fi
}
run() {
  local status=0
  "$@" >"$work/last" 2>&1 </dev/null || status=$?
  sed 's/^/      | /' "$work/last"
  return "$status"
}
fails() { ! run "$@"; }
says() { grep -qF -- "$1" "$work/last"; }
pz() { (cd / && "$home/projectzero" "$@"); }
dc() { (cd "$home" && docker compose "$@"); }
sql() { dc exec -T plane-db sh -c 'psql -XAt -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "$1"' - "$1" </dev/null; }
is() { [ "$(sql "$1")" = "$2" ] || { sql "$1"; false; }; }
runs() { # The app answers, in this version, and the command and Docker agree.
  [ "$(dc exec -T api printenv PZ_VERSION </dev/null)" = "$1" ] &&
    curl -fsS "http://127.0.0.1:$port/api/pz/health/ready" >/dev/null &&
    grep -q "^COMPOSE_FILE=\"releases/$1/docker-compose.yml:state/small.yml\"" "$home/.env" &&
    [ "$(readlink "$home/projectzero")" = "releases/$1/projectzero" ]
}
state() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$home/state/update.json" "$1"; }
# All data, with one line for each table and each file, except what the server writes about itself, when it
# starts and when its timetable says so.
data() {
  dc exec -T plane-db sh -c 'pg_dump --data-only --disable-triggers -U "$POSTGRES_USER" "$POSTGRES_DB" 2>/dev/null \
    -T pz_core_backup_run -T pz_core_setup_code -T pz_core_job -T pz_core_org_settings -T "instance*" -T sessions -T "django_celery*"' </dev/null | python3 -c '
import hashlib, sys
tables, name = {}, None
for line in sys.stdin.buffer:
    if line.startswith(b"COPY "):
        name = line.split()[1].decode()
        tables[name] = []
    elif line == b"\\.\n":
        name = None
    elif name:
        # The roles are written again at each start, and the third column says when.
        tables[name].append(line if name != "public.pz_org_role" else b"\t".join(line.split(b"\t")[3:]))
for name, rows in sorted(tables.items()):
    print(name, len(rows), hashlib.sha256(b"".join(sorted(rows))).hexdigest())'
  dc run --rm -T --no-deps backup bash -c '. common.sh; begin; mkdir /tmp/x; mc mirror -q live/uploads /tmp/x >/dev/null
    cd /tmp/x && find . -type f -print0 | sort -z | xargs -0 -r sha256sum' </dev/null 2>/dev/null
}
as_before() { diff <(echo "$before") <(data); }

echo "== Made-up versions"
docker run -d --name "$project-registry" -p "$registry:5000" registry:3 >/dev/null
last=$(docker run --rm --entrypoint sh "$made-api" -c 'ls projectzero/core/migrations' | grep -E '^[0-9]{4}_' | tail -1)
# migration <name> <the one before> <atomic> <SQL>...
migration() {
  python3 - "$@" <<'PY'
import sys
name, before, atomic, *statements = sys.argv[1:]
print("from django.db import migrations\n\n\nclass Migration(migrations.Migration):")
print(f"    atomic = {atomic}\n    dependencies = [('pz_core', '{before}')]")
print(f"    operations = [migrations.RunSQL(each) for each in {statements!r}]")
PY
}
api_image() { # <version> <lines of a Dockerfile>, with the files in $work/api
  printf 'FROM %s-api\n%s\n' "$made" "$2" | docker build -q -t "$project-api:$1" -f - "$work/api" >/dev/null
}
mkdir "$work/api"
wrong="UPDATE users SET first_name = 'damaged'"
migration 9001_good "${last%.py}" True "CREATE TABLE pz_update_test (id int)" "UPDATE users SET last_name = 'updated'" \
  >"$work/api/9001_good.py"
migration 9002_bad 9001_good False "$wrong" "DROP TABLE pz_core_backup_run" "SELECT 1 / 0" >"$work/api/9002_bad.py"
migration 9002_late 9001_good False "$wrong" >"$work/api/9002_late.py"
migration 9002_slow 9001_good False "$wrong" "SELECT pg_sleep(600)" >"$work/api/9002_slow.py"
printf '#!/bin/sh\necho "This version does not start."\nsleep 5\nexit 1\n' >"$work/api/broken.sh"
to=projectzero/core/migrations/
api_image 1.0.0 ""
api_image 1.1.0 "COPY 9001_good.py $to"
api_image 1.2.0 "COPY 9001_good.py 9002_bad.py $to"
api_image 1.3.0 "COPY 9001_good.py 9002_late.py $to
COPY --chmod=755 broken.sh bin/docker-entrypoint-api-projectzero.sh"
api_image 1.4.0 "COPY 9001_good.py 9002_slow.py $to"
api_image 1.8.0 "COPY 9001_good.py $to
ENV LATER=1"

mkdir "$work/releases"
release() { # <version> <version of the image of the API>
  local name from
  : >"$work/images.txt"
  for name in api web admin live proxy backup updater; do
    from=$made-$name
    [ $name != api ] || from=$project-api:$2
    docker tag "$from" "$PZ_IMAGES/projectzero-$name:build"
    docker push -q "$PZ_IMAGES/projectzero-$name:build" >/dev/null
    echo "$name $(docker buildx imagetools inspect "$PZ_IMAGES/projectzero-$name:build" --format '{{json .Manifest}}' |
      python3 -c 'import json,sys; print(json.load(sys.stdin)["digest"])')" >>"$work/images.txt"
  done
  python3 "$source/release/bundle.py" "$work/images.txt" "$work/releases/$1" --version "$1" >/dev/null
}
for version in 1.0.0 1.1.0 1.2.0 1.3.0 1.4.0 1.8.0; do release $version $version; done
# repack <version> <command in its folder>: a release that somebody has changed, with checksums that fit again.
repack() {
  cp -r "$work/releases/1.1.0" "$work/releases/$1"
  (
    cd "$work/releases/$1"
    mkdir open && tar -xzf projectzero-1.1.0.tar.gz -C open && rm projectzero-1.1.0.tar.gz
    mv open/projectzero-1.1.0 "open/projectzero-$1"
    sed -i "s/1\.1\.0/$1/g" "open/projectzero-$1/release.json" "open/projectzero-$1/docker-compose.yml"
    (cd "open/projectzero-$1" && eval "$2")
    tar -czPf "projectzero-$1.tar.gz" -C open "projectzero-$1" ${3:+"$3"}
    rm -rf open
    sha256sum ./*.tar.gz release.json | sed 's, \./, ,' >SHA256SUMS
  )
}
repack 1.5.0 :
printf x >>"$work/releases/1.5.0/projectzero-1.5.0.tar.gz"
repack 1.6.0 'sed -i "s,ghcr.io/anmarhani/projectzero-web@,evil.example.com/anmarhani/projectzero-web@," release.json'
repack 1.6.1 'sed -i "s/1\.6\.1/1.1.0/g" docker-compose.yml'
echo outside >"$work/releases/outside"
repack 1.7.0 : ../../outside
rm "$work/releases/outside"
echo 1.1.0 >"$work/releases/latest"
python3 "$source/test/releases.py" "$gateway" "$work/releases" >"$work/address" &
pages=$!
until [ -s "$work/address" ]; do sleep 0.2; done

echo "== Install"
mkdir -p "$home/state" "$work/open"
tar -xzf "$work/releases/1.0.0/projectzero-1.0.0.tar.gz" -C "$work/open"
cat >"$home/state/small.yml" <<'YAML'
services:
  worker:
    command: sh -c "python manage.py wait_for_db && python manage.py wait_for_migrations && exec celery -A plane worker -c 1 -l info"
YAML
install() {
  "$work/open/projectzero-1.0.0/projectzero" install --yes --dir "$home" --domain desk.example.com --https proxy \
    --balancer 127.0.0.1/32 --set "COMPOSE_PROJECT_NAME=$project" --set "STACK_SUBNET=$subnet" \
    --set "LISTEN_HTTP_PORT=127.0.0.1:$port" --set "PZ_IMAGES=$PZ_IMAGES" --set "PZ_RELEASES_URL=$(cat "$work/address")" \
    --set GUNICORN_WORKERS=1 --set PZ_UPDATE_HEALTH_SECONDS=300 --set PZ_UPDATE_DRAIN_SECONDS=20 \
    --set "COMPOSE_FILE=releases/1.0.0/docker-compose.yml:state/small.yml"
}
check "a new server is installed" run install
check "it shows the setup code" says "enter this setup code"
check "it runs version 1.0.0" runs 1.0.0
check "it cannot be installed twice" fails install
check "its settings have no mistake" run pz config check
dc exec -T api python manage.py shell -c "
from plane.db.models import User
for n in range(30):
    User.objects.create(email=f'p{n}@example.com', username=f'p{n}', first_name='Person', last_name='before')
" >/dev/null 2>&1 </dev/null
dc run --rm -T backup bash -c '. common.sh; begin; for n in 1 2 3; do head -c 50000 /dev/urandom | mc pipe -q live/uploads/ws/$n.bin; done' >/dev/null 2>&1 </dev/null
people="SELECT count(*), min(first_name), min(last_name) FROM users WHERE email LIKE 'p%@example.com'"
check "people and files are there" is "$people" "30|Person|before"
before=$(data)
check "all of it can be compared" test "$(grep -cE '^public\.users 3[0-9] |  \./ws/[123]\.bin$' <<<"$before")" = 4

echo "== What is refused"
check "it finds the newer version" run pz check
check "it says so" says "Version 1.1.0 is there"
refused() { check "$1" fails pz update "$2" --yes; check "it says why" says "$3"; }
refused "a file with another checksum" 1.5.0 "does not have the right checksum"
refused "an image from another place" 1.6.0 'does not say which image "web" is'
refused "images of another version" 1.6.1 "name an image of another version"
refused "an archive that leads out of its folder" 1.7.0 "is not a release of ProjectZero"
refused "the version that runs" 1.0.0 "is not newer"
refused "a version that is not there" 1.9.9 "was not found"
refused "something that is no version" '1.1.0;id' "is not a version"
check "nothing was changed" as_before
check "version 1.0.0 still runs" runs 1.0.0

echo "== A good update, and back"
check "it works" run pz update --yes
check "version 1.1.0 runs" runs 1.1.0
check "the people are there, with the change of the new version" is "$people" "30|Person|updated"
check "an older version is refused" fails pz update 1.0.0 --yes
check "going back works" run pz rollback --yes
check "version 1.0.0 runs" runs 1.0.0
check "every record and file is as before" as_before

echo "== Updates that do not work"
check "one that cannot change the database is reported" fails pz update 1.2.0 --yes
check "it says so" says "Version 1.0.0 runs again, with the data from before the update"
check "the state says so" test "$(state state)" = rolled_back
check "version 1.0.0 runs" runs 1.0.0
check "every record and file is as before" as_before
check "one that does not start is reported" fails pz update 1.3.0 --yes
check "it says so" says "Version 1.0.0 runs again, with the data from before the update"
check "version 1.0.0 runs" runs 1.0.0
check "every record and file is as before" as_before
check "the databases that were replaced are kept" test "$(sql "SELECT count(*) FROM pg_database WHERE datname LIKE '%_replaced_%'")" = 3

echo "== An update that is killed while it changes the database"
in_migration() {
  for _ in $(seq 150); do
    [ "$(sql "SELECT count(*) FROM pg_stat_activity WHERE query LIKE '%pg_sleep(600)%' AND pid <> pg_backend_pid()" 2>/dev/null)" = 1 ] && return
    sleep 2
  done
  return 1
}
setsid "$home/projectzero" update 1.4.0 --yes >"$work/killed" 2>&1 </dev/null &
killed=$!
check "it is changing the database" in_migration
check "a second one is refused" fails pz update 1.1.0 --yes
check "it says why" says "is running already"
kill -9 -- "-$killed"
wait "$killed" 2>/dev/null || true
check "the status says that it was broken off" run pz status
check "it names the way back" says "It was broken off. Run: projectzero rollback"
check "another update is refused" fails pz update 1.1.0 --yes
check "going back works" run pz rollback
check "version 1.0.0 runs" runs 1.0.0
check "every record and file is as before" as_before

echo "== The button in the app"
check "the updater is switched on" run pz updater on --yes
ask() { dc exec -T api sh -c 'cat > /updates/request.json.new && mv /updates/request.json.new /updates/request.json'; }
shown() { dc exec -T api cat /updates/status.json </dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin)[sys.argv[1]])' "$1"; }
request() { printf '{"id": "%s", "action": "%s", "version": "%s", "at": "%s"}' "$1" "$2" "$3" "$(date -u +%Y-%m-%dT%H:%M:%SZ)"; }
ends() { # <id> <state>
  for _ in $(seq 200); do
    if [ "$(shown id 2>/dev/null)" = "$1" ]; then
      case "$(shown state)" in done | failed | rolled_back) shown message; [ "$(shown state)" = "$2" ]; return ;; esac
    fi
    sleep 3
  done
  return 1
}
id() { python3 -c 'import uuid; print(uuid.uuid4())'; }
app() { dc exec -T api python manage.py shell -c "from projectzero.org.server import updates; $1" </dev/null | tail -1; }
sleep 5
check "the app sees that it is there" test "$(app 'print(updates.updater())')" = here
check "it shows the app that it is there" dc exec -T api grep -q '"version": "1.0.0"' /updates/updater.json
one=$(id)
request "$one" backup "" | ask
check "it makes a backup" ends "$one" done
for bad in '{"action": "update"}' "$(request "$(id)" update '1.1.0; touch /tmp/x')" "$(request "$(id)" update ../../1.1.0)" \
  "$(request "$(id)" uninstall 1.1.0)" "$(request "$(id)" update evil.example.com/x:1.1.0)"; do
  printf '%s' "$bad" | ask
  sleep 5
  asked=$(python3 -c 'import json,sys; print(json.loads(sys.argv[1]).get("id", ""))' "$bad")
  check "a request is refused: ${bad:0:120}" test "$(shown state) $(shown id)" = "failed $asked"
  check "nothing was started" test -z "$(docker ps -aq --filter "name=^$project-update\$")"
done
one=$(id)
request "$one" update 1.0.0 | ask
check "the version that runs is refused" ends "$one" failed
# Whoever has taken over the app tries to make the updater write somewhere else, or read something for them.
dc exec -T api sh -c "rm -f /updates/status.json && ln -s $home/.env /updates/status.json && ln -s $home/.env /updates/request.json" </dev/null
sleep 6
check "a link instead of a file changes nothing" grep -q '^WEB_URL="https://desk.example.com"' "$home/.env"
check "and shows nothing" test "$(dc exec -T api grep -c PASSWORD /updates/status.json </dev/null)" = 0
# As when an admin has checked for a new version and presses the button.
one=$(app '
from projectzero.core.models import OrgSettings
from plane.db.models import User
row = OrgSettings.get()
row.release = {"version": "1.1.0", "min_from": "1.0.0", "notes_url": "https://example.com/1.1.0"}
row.save()
updates.start(User.objects.first(), "1.1.0")
print(updates.current()["id"])')
check "it installs an update that the app asks for" ends "$one" done
check "version 1.1.0 runs" runs 1.1.0
check "the app says how it ended" test "$(app 'print(updates.current()["state"], updates.current()["version"])')" = "done 1.1.0"
sleep 5
check "its files belong to whoever installed the server" run pz status
check "the updater runs in version 1.1.0" test "$(dc exec -T updater printenv PZ_VERSION </dev/null)" = 1.1.0
check "the people are there, with the change of the new version" is "$people" "30|Person|updated"
before=$(data)
one=$(id)
request "$one" update 1.4.0 | ask
check "another update is changing the database" in_migration
docker kill "$project-update" >/dev/null
check "after it is killed, the updater goes back by itself" ends "$one" rolled_back
check "version 1.1.0 runs" runs 1.1.0
check "every record and file is as before" as_before

echo "== Without the internet"
check "a version is written into a file" run pz pack 1.8.0 "$work/offline.tar"
kill "$pages"
docker rm -f "$project-registry" >/dev/null
docker images --format '{{.Repository}}:{{.Tag}}' | grep "^$PZ_IMAGES/.*:1.8.0" | xargs docker rmi >/dev/null
python3 - "$work/offline.tar" "$work/damaged.tar" <<'PY'
import shutil, sys
shutil.copy(*sys.argv[1:])
with open(sys.argv[2], "r+b") as file:
    file.seek(50_000_000)
    file.write(b"damaged")
PY
check "a damaged file is refused" fails pz update --from "$work/damaged.tar" --yes
check "it says why" says "do not have the right checksum"
check "a file that is something else is refused" fails pz update --from "$work/releases/1.8.0/release.json" --yes
from_there() { (cd "$work" && server/projectzero update --from offline.tar --yes); }
check "the update from the file works" run from_there
check "version 1.8.0 runs" runs 1.8.0
check "every record and file is as before" as_before
check "the release before the last one is gone" test ! -e "$home/releases/1.0.0" -a -e "$home/releases/1.1.0"

[ "$failures" = 0 ] && echo "All checks hold." || echo "$failures checks do not hold."
exit "$((failures > 0))"
