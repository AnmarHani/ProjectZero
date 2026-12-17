#!/bin/bash
# SPDX-License-Identifier: AGPL-3.0-only
# Copy the database and the files into a dated folder, then off the server.
# schedule.sh runs it once a day. docs/runbook-backup.md shows how to run it by hand.
. /usr/local/bin/common.sh

started=$(date +%s)
stamp() { date -u -d "@$1" +%Y-%m-%d_%H%M%S; }
name=
new=$backups/.new
detail="the database or the file store did not answer"

at_exit() {
  local status=$? result=failed
  [ "$status" != 0 ] || result=ok
  rm -rf "$secrets" "$new"
  echo "Backup${name:+ $name}: $result, $detail"
  record_run.py backup "$started" "$result" "$detail" || status=1
  exit "$status"
}
begin
# The wait for another script can be long.
started=$(date +%s)
name=$(stamp "$started")

detail="OD_BACKUP_KEEP_DAYS is not a number of days"
[[ ${OD_BACKUP_KEEP_DAYS:-} =~ ^[1-9][0-9]{0,4}$ ]] || exit 1

detail="the database could not be copied"
rm -rf "$new"
mkdir "$new"
# The row counts and the dump see the database at the same moment, so restore-test.sh can compare them exactly.
NEW=$new psql -XqAt -F $'\t' -v ON_ERROR_STOP=1 >"$new/tables" <<'SQL'
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SELECT pg_export_snapshot() AS snapshot \gset
\setenv SNAPSHOT :snapshot
\! pg_dump --format=custom --snapshot="$SNAPSHOT" --file="$NEW/part" && mv "$NEW/part" "$NEW/database.dump"
SELECT format('SELECT %L, count(*) FROM %s', oid::regclass, oid::regclass) FROM pg_class
  WHERE relkind = 'r' AND relnamespace = 'public'::regnamespace
  ORDER BY pg_total_relation_size(oid) DESC LIMIT 20 \gexec
COMMIT;
SQL
[ -f "$new/database.dump" ]

detail="the files could not be copied"
# Start from links to the previous copy: a file that has not changed takes no space twice.
previous=$(dated_folders | tail -1)
[ -z "$previous" ] || cp -al "$previous/files" "$new/files"
mkdir -p "$new/files"
mc mirror --quiet --overwrite --remove "live/$AWS_S3_BUCKET_NAME" "$new/files" >/dev/null
check_files.py --before "$name" "live/$AWS_S3_BUCKET_NAME" "$new/files"
find "$new/files" -type f | wc -l >"$new/file-count"
mv "$new" "$backups/$name"

detail="old backups could not be removed"
oldest=$(stamp $((started - OD_BACKUP_KEEP_DAYS * 86400)))
dated_folders | while read -r folder; do
  [[ $(basename "$folder") > $oldest ]] || rm -rf "$folder"
done

if [ -z "${OD_BACKUP_TARGET:-}" ]; then
  detail="no off-server target"
  exit 0
fi
detail="the copy off the server failed"
target=$(off_server "${OD_BACKUP_TARGET%/}")
# The files first: a dated folder off the server then always has its files beside it. Nothing is deleted there.
mc mirror --quiet --overwrite "$backups/$name/files" "$target/files" >/dev/null
check_files.py "$backups/$name/files" "$target/files"
mc cp --quiet "$backups/$name/"{tables,file-count,database.dump} "$target/$name/" >/dev/null
detail="copied off the server"
