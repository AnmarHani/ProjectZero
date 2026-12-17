#!/bin/bash
# SPDX-License-Identifier: AGPL-3.0-only
# The part of restore.sh that runs in the backup container. Use restore.sh on the server, not this file.
#   restore-inside.sh [--check] <backup folder> [--replace]
#
# The backup goes into a new database, which takes the place of the live one in the last step. Whatever fails before
# that leaves the live database as it was, and the old database is kept under another name.
. /usr/local/bin/common.sh

check=
[ "${1:-}" != --check ] || { check=1; shift; }
folder=${1:-}
replace=${2:-}
[ -n "$folder" ] || die "Name the backup folder."
[[ $replace = "" || $replace = --replace ]] || die "\"$replace\" is not an option. Did you mean --replace?"

now=$(date -u +%Y%m%d%H%M%S)
new=${PGDATABASE}_restore_$now
old=${PGDATABASE}_replaced_$now
created=
copied=$backups/.restore

at_exit() {
  local status=$?
  rm -rf "$secrets" "$copied"
  [ -z "$created" ] || dropdb "$new" || true
  exit "$status"
}
begin

ask() { psql -XAt -v ON_ERROR_STOP=1 -c "$1"; }

if [ -z "$replace" ]; then
  people=0
  [ -z "$(ask "SELECT to_regclass('public.users')")" ] || people=$(ask "SELECT count(*) FROM users")
  [ "$people" = 0 ] || die "The database already has $people people in it, so nothing was restored. To replace it with the backup, add --replace."
fi

case "$folder" in
  s3://*) from=$(off_server "${folder%/}") ;;
  /*) from=${folder%/} ;;
  *) from=$backups/$folder ;;
esac
mc stat --quiet "$from/database.dump" >/dev/null || die "There is no backup in $folder."
[ -z "$check" ] || exit 0

# Off the server, all dated folders share one folder of files beside them.
files=$from/files
[ -d "$files" ] || files=${from%/*}/files

echo "Reading the backup."
rm -rf "$copied"
mkdir "$copied"
mc cp --quiet "$from/"{file-count,database.dump} "$copied/" >/dev/null
pg_restore --list "$copied/database.dump" >/dev/null

echo "Copying the files back."
mc mb --quiet --ignore-existing "live/$AWS_S3_BUCKET_NAME" >/dev/null
wanted=$(cat "$copied/file-count")
found=$(mc ls --recursive "$files" | wc -l) || found=0
if [ "$found" -gt 0 ]; then
  mc mirror --quiet --overwrite "$files" "live/$AWS_S3_BUCKET_NAME" >/dev/null
  check_files.py "$files" "live/$AWS_S3_BUCKET_NAME"
fi

echo "Restoring the database."
createdb "$new"
created=1
pg_restore --exit-on-error --no-owner --no-acl --dbname="$new" "$copied/database.dump"
psql -Xq -d "$new" -v ON_ERROR_STOP=1 -c ANALYZE

psql -Xq -d postgres -v ON_ERROR_STOP=1 -v live="$PGDATABASE" -v new="$new" -v old="$old" <<'SQL'
BEGIN;
ALTER DATABASE :"live" RENAME TO :"old";
ALTER DATABASE :"new" RENAME TO :"live";
COMMIT;
SQL
created=
echo "The backup is in place. The database that was there before is kept under the name $old."
[ "$found" -ge "$wanted" ] ||
  echo "Warning: this backup had $wanted files, and only $found were found in $files. Nobody can open the others."
