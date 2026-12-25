#!/bin/bash
# SPDX-License-Identifier: AGPL-3.0-only
# Try the backup scripts on a small stack of their own, with made-up passwords. About 10 minutes.
#   PZ_TEST_PROJECT=projectzero-test-backup deployments/projectzero/backup/test.sh
# It needs the images projectzero-api and projectzero-backup, or those named in PZ_IMAGE_API and PZ_IMAGE_BACKUP, and
# builds nothing.
set -euo pipefail
cd "$(dirname "$0")/../../.."

# A test must never meet the real stack, which is called projectzero.
export COMPOSE_PROJECT_NAME=${PZ_TEST_PROJECT:-projectzero-test-backup}
dc() { docker compose --env-file .env -f deployments/projectzero/docker-compose.yml "$@"; }
export WEB_URL=http://localhost TRUSTED_PROXIES=10.0.0.0/8 STACK_SUBNET=${STACK_SUBNET:-172.30.171.0/24}
[[ $COMPOSE_PROJECT_NAME = projectzero-test-* ]] && [ "$(dc config | sed -n 's/^name: //p')" = "$COMPOSE_PROJECT_NAME" ] || {
  echo "PZ_TEST_PROJECT must start with projectzero-test-." >&2
  exit 2
}
docker image inspect "${PZ_IMAGE_API:-projectzero-api}" "${PZ_IMAGE_BACKUP:-projectzero-backup}" >/dev/null

export POSTGRES_USER=test_owner POSTGRES_DB=test_desk POSTGRES_PASSWORD="pg-$RANDOM-/+'\"x" AWS_S3_BUCKET_NAME=uploads
export AWS_ACCESS_KEY_ID="id-$RANDOM-key" AWS_SECRET_ACCESS_KEY="s3-$RANDOM-/+\"x"
DATABASE_URL=$(python3 -c '
import os, urllib.parse
user, password, name = (os.environ[f"POSTGRES_{part}"] for part in ("USER", "PASSWORD", "DB"))
print(f"postgresql://{user}:{urllib.parse.quote(password, safe=str())}@plane-db:5432/{name}")')
export DATABASE_URL
export PZ_BACKUP_TARGET='' PZ_BACKUP_KEY='' PZ_BACKUP_S3_ENDPOINT=http://plane-minio:9000
export PZ_BACKUP_S3_ACCESS_KEY=$AWS_ACCESS_KEY_ID PZ_BACKUP_S3_SECRET_KEY=$AWS_SECRET_ACCESS_KEY
# Memory counts as another disk, so this stands for a mounted share.
PZ_BACKUP_MOUNT=$(mktemp -d -p /dev/shm projectzero-test.XXXXXX)
export PZ_BACKUP_MOUNT

work=$(mktemp -d)
exec 9>/tmp/projectzero-test.lock
flock 9

clean_up() {
  [ -z "${watcher:-}" ] || kill "$watcher"
  # The container wrote these files as root.
  dc run --rm -T --no-deps backup sh -c "rm -rf '${PZ_BACKUP_MOUNT:?}'/*" >/dev/null 2>&1 || true
  dc down --volumes --timeout 2 >/dev/null 2>&1
  rm -rf "${work:?}" "${PZ_BACKUP_MOUNT:?}"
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
last_run="SELECT kind, ok, detail FROM pz_core_backup_run ORDER BY created_at DESC LIMIT 1"
newest() { inside 'dated_folders | tail -1'; }
# Everything in the live database except the record of backups, and the names of all databases.
live_state() {
  {
    sql "SELECT datname FROM pg_database ORDER BY 1"
    dc exec -T plane-db pg_dump -U "$POSTGRES_USER" -T pz_core_backup_run "$POSTGRES_DB" </dev/null
    # Each dump begins and ends with a random word of its own.
  } | grep -vE '^\\(un)?restrict ' | sha256sum
}

echo "== Starting a database and a file store, and creating the tables"
dc up -d --no-build plane-db plane-minio >/dev/null 2>&1
tool --no-deps -e DATABASE_URL migrator sh -c "python manage.py wait_for_db && python manage.py migrate -v 0" \
  >"$work/migrate" 2>&1 || { tail -20 "$work/migrate"; exit 1; }
check "a new server has nobody in it" is "SELECT count(*) FROM users" 0
tool --no-deps -e DATABASE_URL migrator python manage.py shell -c "
from projectzero.core.audit_models import AuditEntry
from plane.db.models import User
for n in range(30):
    User.objects.create(email=f'p{n}@example.com', username=f'p{n}')
    AuditEntry.objects.create(action='test.made', target_type='person', actor_name=f'Person {n}', after={'n': n})
" >/dev/null 2>&1
# The bucket "elsewhere" stands for a store off the server. The last file has a name of more than 200 bytes.
inside 'mc mb -q live/uploads live/elsewhere >/dev/null
  for n in $(seq 12); do
    title=ملف
    [ $n != 12 ] || title=$(printf "ملف%.0s" $(seq 33))
    { echo WORD-IN-FILE; head -c $((n * 10000)) /dev/urandom; } | mc pipe -q "live/uploads/ws/$n-$title a+b.bin"
  done' >/dev/null
# What the live store holds, names and contents.
live_files() {
  inside 'mkdir /tmp/live && cd /tmp/live && mc mirror -q live/uploads . >/dev/null
    find . -type f -print0 | sort -z | xargs -0 -r sha256sum'
}
uploaded=$(live_files)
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
check "a target on the same disk is refused" fails with PZ_BACKUP_TARGET=/backups backup.sh
check "that is recorded" is "$last_run" "backup|f|the copy off the server failed"
inside 'mkdir /backups/2020-01-01_020000'
check "a backup to a share works" run with "PZ_BACKUP_TARGET=$PZ_BACKUP_MOUNT" backup.sh
check "it is recorded" is "$last_run" "backup|t|copied off the server"
check "the share has the dump and all files" inside "cd $PZ_BACKUP_MOUNT && ls */database.dump >/dev/null &&
  test \$(find files -type f | wc -l) = 12"
check "a backup older than 14 days is gone" inside 'test ! -e /backups/2020-01-01_020000'
check "the newer ones are kept" inside "test -e $first/database.dump"
check "a backup to an s3:// address works" run with PZ_BACKUP_TARGET=s3://elsewhere/desk backup.sh
check "a missing bucket is noticed" fails with PZ_BACKUP_TARGET=s3://no-such-bucket/desk backup.sh
check "it says why" says NoSuchBucket
check "it names no file" eval '! says ملف'

echo "== Encrypted copies, beside those that are not"
bucket=s3://elsewhere/desk
# How many places in the files and the newest dated folder there show something of ours: a word from the files, the mark
# of a dump, or a name.
readable() { # <share or bucket> <files or files-encrypted>
  inside "mkdir /tmp/off && ln -s $PZ_BACKUP_MOUNT /tmp/off/share && mc mirror -q live/elsewhere/desk /tmp/off/bucket >/dev/null
    cd /tmp/off/$1 && set -- $2 \$(ls -d 20* | tail -1)
    { grep -rlaE 'WORD-IN-FILE|PGDMP' \"\$@\" || true; find \"\$@\" | grep -E 'ملف|database|tables' || true; } | wc -l"
}
# A file that is sent again gets another content on the share and another time in the bucket.
sent() {
  inside "cd $PZ_BACKUP_MOUNT && find files-encrypted -type f | sort | xargs sha256sum
    mc ls -r --json live/elsewhere/desk/files-encrypted"
}
check "without a key both can be read" test "$(readable share files)-$(readable bucket files)" = 27-27
PZ_BACKUP_KEY="key-$RANDOM$RANDOM$RANDOM-/+x"
check "a backup to a share works" run with "PZ_BACKUP_TARGET=$PZ_BACKUP_MOUNT" backup.sh
check "it is recorded" is "$last_run" "backup|t|copied off the server, encrypted"
check "a backup to an s3:// address works" run with "PZ_BACKUP_TARGET=$bucket" backup.sh
check "it is recorded" is "$last_run" "backup|t|copied off the server, encrypted"
check "nothing in either can be read" test "$(readable share files-encrypted)-$(readable bucket files-encrypted)" = 0-0
before=$(sent)
check "both have all 12 files" test "$(wc -l <<<"$before")" = 24
check "a second backup to the share works" run with "PZ_BACKUP_TARGET=$PZ_BACKUP_MOUNT" backup.sh
check "a second backup to the bucket works" run with "PZ_BACKUP_TARGET=$bucket" backup.sh
check "they sent no file again" test "$before" = "$(sent)"
check "the key is on no disk" inside "! printf %s \"\$PZ_BACKUP_KEY\" | grep -rqFf - /backups $PZ_BACKUP_MOUNT"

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
  sh -c "test -s '$work/writes' && ! grep -v 'INSERT INTO pz_core_backup_run' '$work/writes'"

echo "== restore.sh"
# It ends by starting the whole stack, for which a test machine has no room.
mkdir "$work/bin"
cat >"$work/bin/docker" <<SHIM
#!/bin/sh
case "\$*" in *" up -d") echo "(the whole stack would start here)"; exit ;; esac
exec $(command -v docker) "\$@"
SHIM
chmod +x "$work/bin/docker"
restore() { PATH="$work/bin:$PATH" deployments/projectzero/backup/restore.sh "$@"; }
restore_without_name() { POSTGRES_DB='' restore "$@"; }
restore_with_key() { PZ_BACKUP_KEY=$1 restore "${@:2}"; }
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
check "audit entries are still protected" fails sql "DELETE FROM pz_core_audit"

echo "== A new server: an empty database, and only the copy off the server"
dc rm --stop --force --volumes plane-db >/dev/null 2>&1
docker volume rm "${COMPOSE_PROJECT_NAME}_pgdata" "${COMPOSE_PROJECT_NAME}_backups" >/dev/null
dc up -d --no-build plane-db >/dev/null 2>&1
on_share() { inside "ls -d $PZ_BACKUP_MOUNT/20*"; }
in_bucket() { inside 'mc ls off/elsewhere/desk/ | grep -o "20[0-9_-]*/"' | sed "s|^|$bucket/|"; }
no_files() { inside 'mc rm -q --recursive --force live/uploads/ws >/dev/null'; }
# The first ones were made without a key, the last ones with it.
share=$(on_share | head -1) sealed_share=$(on_share | tail -1)
address=$(in_bucket | head -1) sealed_address=$(in_bucket | tail -1)
no_files
before=$(live_state)
check "it refuses an encrypted backup without a key" fails restore_with_key '' "$sealed_share"
check "it says why" says "is encrypted, and PZ_BACKUP_KEY in .env is empty, so nothing was restored"
check "it refuses another key" fails restore_with_key another-key "$sealed_address"
check "it says why" says "was encrypted with another key than PZ_BACKUP_KEY in .env, so nothing was restored"
check "the database is as empty as before, and so is the file store" test "$before-" = "$(live_state)-$(live_files)"
check "it restores an encrypted backup from the share without --replace" run restore "$sealed_share"
check "the people are back" is "SELECT count(*) FROM users" 30
check "every file is back, with its name and content" test "$uploaded" = "$(live_files)"
check "now it refuses again" fails restore "$sealed_share"
no_files
check "it restores an encrypted backup from an s3:// address" run restore "$sealed_address" --replace
check "every file is back, with its name and content" test "$uploaded" = "$(live_files)"
no_files
inside "rm $PZ_BACKUP_MOUNT/files/ws/3-*"
check "it restores an older backup, not encrypted, from the share" run restore "$share" --replace
check "it warns about a file that is gone from the share" says "had 12 files, and only 11 were found"
no_files
check "it restores one without a key from an s3:// address" run restore_with_key '' "$address" --replace
check "every file is back, with its name and content" test "$uploaded" = "$(live_files)"
no_files
# Only one byte would have to differ. Four are written, because one could be the same by chance.
inside "cd $PZ_BACKUP_MOUNT && cp -r $sealed_share damaged
  for file in \$(ls -S damaged/* | head -1) \$(ls files-encrypted/ws/* | head -1); do
    printf oops | dd of=\$file bs=1 seek=5000 conv=notrunc
  done"
before=$(live_state)
check "a changed dump is noticed" fails restore "$PZ_BACKUP_MOUNT/damaged" --replace
check "it says so" says "The database in this backup is damaged or could not be read, so nothing was restored."
check "the live database is the same as before" test "$before" = "$(live_state)"
check "with a changed file the others are restored" run restore "$sealed_share" --replace
check "it says so" says "are damaged and were left out"
check "it names the file" grep -qE '^  ws/[0-9]+-ملف a\+b\.bin$' "$work/last"
check "the other 11 are back" test "$(live_files | wc -l)" = 11
check "a backup and a restore test work afterwards" run tool backup sh -c "backup.sh && restore-test.sh"

echo "== Passwords"
kill "$watcher"
wait "$watcher" 2>/dev/null || true
watcher=
printf '%s\n' "$POSTGRES_PASSWORD" "$AWS_SECRET_ACCESS_KEY" "$AWS_ACCESS_KEY_ID" "$PZ_BACKUP_KEY" >"$work/secrets"
shows_no_secret() { ! grep -Ff "$work/secrets" "$1"; }
check "no password or key is in the output" shows_no_secret "$work/output"
check "none is in the list of running programs" shows_no_secret "$work/processes"
check "that list did show the tools at work" sh -c "grep -q 'pg_dump --format=custom' '$work/processes' && grep -q 'rclone copy' '$work/processes'"

[ "$failures" = 0 ] && echo "All checks hold." || echo "$failures checks do not hold."
exit "$((failures > 0))"
