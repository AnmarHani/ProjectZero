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
  /* | s3://*) folder=${folder%/} ;;
  *) folder=$backups/$folder ;;
esac
name=${folder##*/}
open_place "${folder%/*}/"
# 3 means that there is no such folder.
listing=$(rclone lsf "off:$name" 2>"$secrets/error") || [ $? = 3 ] || {
  cat "$secrets/error" >&2
  die "$folder could not be read, so nothing was restored."
}
has() { grep -qxE "$1" <<<"$listing"; }
from=off:
# Off the server, all dated folders share one folder of files beside them.
files=files
if has 'database\.dump'; then
  ! has files/ || files=$name/files
elif has '[0-9a-v]{26}'; then
  # That is how encrypted names look.
  from=sealed:
  files=files-encrypted
  [ -n "${PZ_BACKUP_KEY:-}" ] ||
    die "The backup in $folder is encrypted, and PZ_BACKUP_KEY in .env is empty, so nothing was restored."
  [ -n "$(rclone lsf "sealed:$name/database.dump" 2>/dev/null)" ] ||
    die "The backup in $folder was encrypted with another key than PZ_BACKUP_KEY in .env, so nothing was restored."
else
  die "There is no backup in $folder."
fi
[ -z "$check" ] || exit 0

echo "Reading the backup."
rm -rf "$copied"
mkdir "$copied"
copy --include '/{file-count,long-names,database.dump}' "$from$name" "$copied" &&
  pg_restore --list "$copied/database.dump" >/dev/null ||
  die "The database in this backup is damaged or could not be read, so nothing was restored."

echo "Copying the files back."
mc mb --quiet --ignore-existing "live/$AWS_S3_BUCKET_NAME" >/dev/null
wanted=$(cat "$copied/file-count")
found=$(rclone lsf --recursive --files-only "$from$files" | wc -l) || found=0
damaged=
if [ "$found" -gt 0 ]; then
  copy "$from$files" "live:$AWS_S3_BUCKET_NAME" || {
    # A damaged file must not keep the others and the database from coming back. Any other error ends the restore.
    damaged='failed to authenticate decrypted block|not an encrypted file|too short to be encrypted|truncated block header'
    ! grep -qvE "$damaged" "$secrets/error" || exit 1
    echo "These files are damaged:"
    sed -nE 's/.* ERROR : (.*): Failed to copy: .*/  \1/p' "$secrets/error" | sort -u
  }
  check_files.py "$from$files" "live:$AWS_S3_BUCKET_NAME" || [ -n "$damaged" ]
fi
if [ -e "$copied/long-names" ]; then
  while IFS= read -r -d '' file; do
    rclone moveto "live:$AWS_S3_BUCKET_NAME/$(short_name "$file")" "live:$AWS_S3_BUCKET_NAME/$file" </dev/null ||
      echo "Warning: a file with a very long name did not come back."
  done <"$copied/long-names"
fi

echo "Restoring the database."
# What an earlier restore left behind when it was killed.
ask "SELECT datname FROM pg_database WHERE datname ~ ('^' || current_database() || '_restore_[0-9]{14}\$')" |
  while read -r left; do dropdb --force "$left"; done
createdb "$new"
created=1
pg_restore --exit-on-error --no-owner --no-acl --dbname="$new" "$copied/database.dump"
psql -Xq -d "$new" -v ON_ERROR_STOP=1 -c ANALYZE

psql -Xq -d postgres -v ON_ERROR_STOP=1 -v live="$PGDATABASE" -v new="$new" -v old="$old" <<'SQL'
-- ProjectZero is stopped, but a change of the database that was broken off can still be at work.
SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = :'live' \g /dev/null
BEGIN;
ALTER DATABASE :"live" RENAME TO :"old";
ALTER DATABASE :"new" RENAME TO :"live";
COMMIT;
SQL
created=
echo "The backup is in place. The database that was there before is kept under the name $old."
[ "$found" -ge "$wanted" ] ||
  echo "Warning: this backup had $wanted files, and only $found were found in ${folder%/*}/$files. Nobody can open the others."
[ -z "$damaged" ] ||
  echo "Warning: some files in ${folder%/*}/$files are damaged and were left out. Their names stand above. Nobody can open them."
