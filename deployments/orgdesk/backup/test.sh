#!/bin/bash
# SPDX-License-Identifier: AGPL-3.0-only
# Try the backup scripts on a small stack of their own, with made-up passwords. About 5 minutes.
#   OD_TEST_PROJECT=orgdesk-test-backup deployments/orgdesk/backup/test.sh
# It needs the images orgdesk-api and orgdesk-backup, and builds nothing.
set -euo pipefail
cd "$(dirname "$0")/../../.."

# A test must never meet the real stack, which is called orgdesk.
export COMPOSE_PROJECT_NAME=${OD_TEST_PROJECT:-orgdesk-test-backup}
dc() { docker compose --env-file .env -f deployments/orgdesk/docker-compose.yml "$@"; }
export WEB_URL=http://localhost TRUSTED_PROXIES=10.0.0.0/8 STACK_SUBNET=${STACK_SUBNET:-172.30.171.0/24}
[[ $COMPOSE_PROJECT_NAME = orgdesk-test-* ]] && [ "$(dc config | sed -n 's/^name: //p')" = "$COMPOSE_PROJECT_NAME" ] || {
  echo "OD_TEST_PROJECT must start with orgdesk-test-." >&2
  exit 2
}
docker image inspect orgdesk-api orgdesk-backup >/dev/null

export POSTGRES_USER=test_owner POSTGRES_DB=test_desk POSTGRES_PASSWORD="pg-$RANDOM-/+'\"x" AWS_S3_BUCKET_NAME=uploads
export AWS_ACCESS_KEY_ID="id-$RANDOM-key" AWS_SECRET_ACCESS_KEY="s3-$RANDOM-/+\"x"
DATABASE_URL=$(python3 -c '
import os, urllib.parse
user, password, name = (os.environ[f"POSTGRES_{part}"] for part in ("USER", "PASSWORD", "DB"))
print(f"postgresql://{user}:{urllib.parse.quote(password, safe=str())}@plane-db:5432/{name}")')
export DATABASE_URL
export OD_BACKUP_TARGET='' OD_BACKUP_S3_ENDPOINT=http://plane-minio:9000
export OD_BACKUP_S3_ACCESS_KEY=$AWS_ACCESS_KEY_ID OD_BACKUP_S3_SECRET_KEY=$AWS_SECRET_ACCESS_KEY
# Memory counts as another disk, so this stands for a mounted share.
OD_BACKUP_MOUNT=$(mktemp -d -p /dev/shm orgdesk-test.XXXXXX)
export OD_BACKUP_MOUNT

work=$(mktemp -d)
exec 9>/tmp/orgdesk-test.lock
flock 9

clean_up() {
  [ -z "${watcher:-}" ] || kill "$watcher"
  # The container wrote these files as root.
  dc run --rm -T --no-deps backup sh -c "rm -rf '${OD_BACKUP_MOUNT:?}'/*" >/dev/null 2>&1 || true
  dc down --volumes --timeout 2 >/dev/null 2>&1
  rm -rf "${work:?}" "${OD_BACKUP_MOUNT:?}"
}
trap clean_up EXIT

failures=0
check() { # <what is expected> <command that is true when it holds>
  if "${@:2}"; then echo "ok    $1"; else
    echo "WRONG $1"
    failures=$((failures + 1))
  fi
}
# Run something, show its output and keep it.
run() {
  local status=0
  "$@" >"$work/last" 2>&1 9>&- || status=$?
  grep -v -e ' Container ' -e ' Network ' -e '^ *$' "$work/last" | sed 's/^/      | /' || true
  cat "$work/last" >>"$work/output"
  return "$status"
}
fails() { ! run "$@"; }
says() { grep -qF -- "$1" "$work/last"; }
tool() { dc run --rm -T "$@"; }
with() { tool -e "$1" backup "${@:2}"; }
# The same for one line of shell, with the settings of mc at hand.
inside() { tool backup bash -c ". common.sh; begin; $1" 2>/dev/null; }
sql() { dc exec -T plane-db psql -XAt -U "$POSTGRES_USER" -d "${2:-$POSTGRES_DB}" -c "$1" </dev/null; }
is() { [ "$(sql "$1")" = "$2" ] || { sql "$1"; false; }; }
last_run="SELECT kind, ok, detail FROM od_core_backup_run ORDER BY created_at DESC LIMIT 1"
newest() { inside 'dated_folders | tail -1'; }
# Everything in the live database except the record of backups, and the names of all databases.
live_state() {
  {
    sql "SELECT datname FROM pg_database ORDER BY 1"
    dc exec -T plane-db pg_dump -U "$POSTGRES_USER" -T od_core_backup_run "$POSTGRES_DB" </dev/null
  } | sha256sum
}

echo "== Starting a database and a file store, and creating the tables"
dc up -d --no-build plane-db plane-minio >/dev/null 2>&1
tool --no-deps -e DATABASE_URL migrator sh -c "python manage.py wait_for_db && python manage.py migrate -v 0" \
  >"$work/migrate" 2>&1 || { tail -20 "$work/migrate"; exit 1; }
check "a new server has nobody in it" is "SELECT count(*) FROM users" 0
tool --no-deps -e DATABASE_URL migrator python manage.py shell -c "
from orgdesk.core.audit_models import AuditEntry
from plane.db.models import User
for n in range(30):
    User.objects.create(email=f'p{n}@example.com', username=f'p{n}')
    AuditEntry.objects.create(action='test.made', target_type='person', actor_name=f'Person {n}', after={'n': n})
" >/dev/null 2>&1
# The bucket "elsewhere" stands for a store off the server.
inside 'mc mb -q live/uploads live/elsewhere >/dev/null
  for n in $(seq 12); do head -c $((n * 10000)) /dev/urandom | mc pipe -q "live/uploads/ws/$n-ملف a+b.bin"; done' >/dev/null
sql "ALTER SYSTEM SET log_statement = 'mod'" >/dev/null
sql "SELECT pg_reload_conf()" >/dev/null
(while :; do ps -eww -o args; sleep 0.05; done >>"$work/processes") 9>&- &
watcher=$!

echo "== backup.sh"
check "a backup without a target works" run tool backup backup.sh
check "it is recorded" is "$last_run" "backup|t|no off-server target"
first=$(newest)
check "the dump and all 12 files are there" inside "pg_restore --list $first/database.dump | grep -c 'TABLE DATA public users' >/dev/null &&
  test \$(find $first/files -type f | wc -l) = 12"
check "a target on the same disk is refused" fails with OD_BACKUP_TARGET=/backups backup.sh
check "that is recorded" is "$last_run" "backup|f|the copy off the server failed"
inside 'mkdir /backups/2020-01-01_020000'
check "a backup to a share works" run with "OD_BACKUP_TARGET=$OD_BACKUP_MOUNT" backup.sh
check "it is recorded" is "$last_run" "backup|t|copied off the server"
check "the share has the dump and all files" inside "cd $OD_BACKUP_MOUNT && ls */database.dump >/dev/null &&
  test \$(find files -type f | wc -l) = 12"
check "a backup older than 14 days is gone" inside 'test ! -e /backups/2020-01-01_020000'
check "the newer ones are kept" inside "test -e $first/database.dump"
check "a backup to an s3:// address works" run with OD_BACKUP_TARGET=s3://elsewhere/desk backup.sh
check "a missing bucket is noticed" fails with OD_BACKUP_TARGET=s3://no-such-bucket/desk backup.sh

echo "== restore-test.sh"
before=$(live_state)
since=$(date +%s)
check "the test passes" run tool backup restore-test.sh
last=$(newest)
check "it is recorded" is "$last_run" \
  "restore_test|t|${last##*/} restored, 20 tables, the newest audit entry and 10 files match"
for setting in PGHOST PGUSER PGPASSWORD PGDATABASE AWS_S3_BUCKET_NAME; do
  check "it refuses an empty $setting" fails with "$setting=" restore-test.sh
done
check "it fails with the name of another database" fails with PGDATABASE=postgres restore-test.sh
inside "rm '$last/files/ws/7-ملف a+b.bin'"
check "a file missing from the backup is noticed" fails tool backup restore-test.sh
check "the record names the file check" is "$last_run" \
  "restore_test|f|${last##*/}: file check: 1 of 12 files are missing or have another size, 0 of 10 checksums differ"
inside "sed -i 's/^users\t30/users\t31/' $last/tables
  for file in $last/files/ws/*; do tr a b <\"\$file\" >/tmp/changed; cat /tmp/changed >\"\$file\"; done"
check "wrong row counts and changed files are noticed" fails tool backup restore-test.sh
check "the live database is the same as before all of this" test "$before" = "$(live_state)"
dc logs --no-log-prefix --since "$since" plane-db 2>/dev/null | grep -E 'statement:|execute ' >"$work/writes" || true
check "the live server was written to $(wc -l <"$work/writes") times, always to add a record" \
  sh -c "test -s '$work/writes' && ! grep -v 'INSERT INTO od_core_backup_run' '$work/writes'"

echo "== restore.sh"
# It ends by starting the whole stack, for which a test machine has no room.
mkdir "$work/bin"
cat >"$work/bin/docker" <<SHIM
#!/bin/sh
case "\$*" in *" up -d") echo "(the whole stack would start here)"; exit ;; esac
exec $(command -v docker) "\$@"
SHIM
chmod +x "$work/bin/docker"
restore() { PATH="$work/bin:$PATH" deployments/orgdesk/backup/restore.sh "$@"; }
restore_without_name() { POSTGRES_DB='' restore "$@"; }
sql "UPDATE users SET first_name = 'after the backup'" >/dev/null
before=$(live_state)
check "it refuses a database with people in it" fails restore "${first##*/}"
check "it says why" says "already has 30 people in it, so nothing was restored"
check "it refuses a folder that does not exist" fails restore 2026-01-01_000000 --replace
check "it refuses an option it does not know" fails restore "${first##*/}" --force
check "it refuses an empty database name" fails restore_without_name "${first##*/}" --replace
inside "mkdir /backups/broken && cd $first && cp -r files file-count /backups/broken &&
  head -c 200000 database.dump >/backups/broken/database.dump"
check "a damaged dump is not restored" fails restore /backups/broken --replace
check "it says why" says "could not read from input file"
check "the live database is the same as before all of this" test "$before" = "$(live_state)"
inside 'mc rm -q --recursive --force live/uploads/ws >/dev/null'
check "with --replace it restores" run restore "${first##*/}" --replace
check "the people are as they were in the backup" is "SELECT count(*), count(nullif(first_name, '')) FROM users" "30|0"
check "the files are back" inside 'test $(mc ls -r live/uploads | wc -l) = 12'
old=$(sql "SELECT datname FROM pg_database WHERE datname LIKE '%replaced%'")
check "the old database is kept as $old" test "$(sql "SELECT count(*) FROM users WHERE first_name <> ''" "$old")" = 30
check "audit entries are still protected" fails sql "DELETE FROM od_core_audit"

echo "== A new server: an empty database, and only the copy off the server"
dc rm --stop --force --volumes plane-db >/dev/null 2>&1
docker volume rm "${COMPOSE_PROJECT_NAME}_pgdata" "${COMPOSE_PROJECT_NAME}_backups" >/dev/null
dc up -d --no-build plane-db >/dev/null 2>&1
share=$(inside "ls -d $OD_BACKUP_MOUNT/20*")
inside "rm $OD_BACKUP_MOUNT/files/ws/3-*"
check "it restores from the share without --replace" run restore "$share"
check "it warns about a file that is gone from the share" says "had 12 files, and only 11 were found"
check "the people are back" is "SELECT count(*) FROM users" 30
check "now it refuses again" fails restore "$share"
address=s3://elsewhere/desk/$(inside 'mc ls off/elsewhere/desk/ | grep -o "20[0-9_-]*/" | tail -1')
inside 'mc rm -q --recursive --force live/uploads/ws >/dev/null'
check "it restores from an s3:// address" run restore "$address" --replace
check "the files are back" inside 'test $(mc ls -r live/uploads | wc -l) = 12'
check "a backup and a restore test work afterwards" run tool backup sh -c "backup.sh && restore-test.sh"

echo "== Passwords"
kill "$watcher"
wait "$watcher" 2>/dev/null || true
watcher=
printf '%s\n' "$POSTGRES_PASSWORD" "$AWS_SECRET_ACCESS_KEY" "$AWS_ACCESS_KEY_ID" >"$work/secrets"
shows_no_secret() { ! grep -Ff "$work/secrets" "$1"; }
check "no password or key is in the output" shows_no_secret "$work/output"
check "none is in the list of running programs" shows_no_secret "$work/processes"
check "that list did show the tools at work" grep -q "pg_dump --format=custom" "$work/processes"

[ "$failures" = 0 ] && echo "All checks hold." || echo "$failures checks do not hold."
exit "$((failures > 0))"
