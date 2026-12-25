#!/bin/bash
# SPDX-License-Identifier: AGPL-3.0-only
# Copy the database and the files into a dated folder, then off the server.
# schedule.sh runs it once a day. docs/backup-and-restore.md shows how to run it by hand.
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

detail="PZ_BACKUP_KEEP_DAYS is not a number of days"
[[ ${PZ_BACKUP_KEEP_DAYS:-} =~ ^[1-9][0-9]{0,4}$ ]] || exit 1

detail="the database could not be copied"
# Without the sign-ins: whoever got hold of a new copy could use them. After a restore everybody signs in again.
rm -rf "$new"
mkdir "$new"
# The row counts and the dump see the database at the same moment, so restore-test.sh can compare them exactly.
NEW=$new psql -XqAt -F $'\t' -v ON_ERROR_STOP=1 >"$new/tables" <<'SQL'
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SELECT pg_export_snapshot() AS snapshot \gset
\setenv SNAPSHOT :snapshot
\! pg_dump --format=custom --exclude-table-data=public.sessions --snapshot="$SNAPSHOT" --file="$NEW/part" && mv "$NEW/part" "$NEW/database.dump"
SELECT format('SELECT %L, count(*) FROM %s', oid::regclass, oid::regclass) FROM pg_class
  WHERE relkind = 'r' AND relnamespace = 'public'::regnamespace AND relname <> 'sessions'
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
check_files.py --before "$name" "live:$AWS_S3_BUCKET_NAME" "$new/files"
find "$new/files" -type f | wc -l >"$new/file-count"
mv "$new" "$backups/$name"

detail="old backups could not be removed"
oldest=$(stamp $((started - PZ_BACKUP_KEEP_DAYS * 86400)))
dated_folders | while read -r folder; do
  [[ $(basename "$folder") > $oldest ]] || rm -rf "$folder"
done

if [ -z "${PZ_BACKUP_TARGET:-}" ]; then
  detail="no off-server target"
  exit 0
fi
detail="the copy off the server failed"
target=${PZ_BACKUP_TARGET%/}
[[ $target != /* ]] || check_share "$target"
open_place "$target"
to=off:
files=files
copied="copied off the server"
source=$backups/$name
if [ -n "${PZ_BACKUP_KEY:-}" ]; then
  to=sealed:
  # A folder of its own, because the older backups there still need "files".
  files=files-encrypted
  copied="copied off the server, encrypted"
  # Encrypted, a name of more than 143 bytes grows over the 255 that disks and many stores allow. Such a file goes under
  # a short name, and a list beside the dump keeps its own. This copy is made of links.
  source=$new
  cp -al "$backups/$name" "$source"
  mkdir -p "$source/files/long-names"
  LC_ALL=C find "$source/files" -type f -regex '.*/[^/]\{144,\}' -print0 | while IFS= read -r -d '' file; do
    file=${file#"$source/files/"}
    mv "$source/files/$file" "$source/files/$(short_name "$file")"
    printf '%s\0' "$file"
  done >"$source/long-names"
fi
# The files first: a dated folder off the server then always has its files beside it. The dump is the last, because
# restore.sh takes a folder with a dump for a whole one. Nothing is deleted there.
copy "$source/files" "$to$files"
check_files.py "$source/files" "$to$files"
for file in long-names tables file-count database.dump; do
  [ ! -e "$source/$file" ] || copy "$source/$file" "$to$name"
done
detail=$copied
