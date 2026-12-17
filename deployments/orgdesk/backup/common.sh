# SPDX-License-Identifier: AGPL-3.0-only
# Read by the scripts beside it. Passwords come from the environment and never go on a command line, because every
# account on the server can read those.
# shellcheck shell=bash
set -euo pipefail
umask 077

backups=/backups

die() {
  echo "$*" >&2
  exit 1
}

# With an empty value the tools would pick something else to connect to, so stop before anything happens.
for name in PGHOST PGUSER PGPASSWORD PGDATABASE S3_ENDPOINT AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_S3_BUCKET_NAME; do
  [ -n "${!name:-}" ] || die "$name is empty, so nothing was done. Check the POSTGRES_ and AWS_ lines in .env."
done

dated_folders() {
  find "$backups" -mindepth 1 -maxdepth 1 -type d \
    -name '20[0-9][0-9]-[01][0-9]-[0-3][0-9]_[0-2][0-9][0-5][0-9][0-5][0-9]' | sort
}

# Turn an s3:// address or the path of a share into what mc expects.
off_server() {
  case "$1" in
    s3://?*) echo "off/${1#s3://}" ;;
    /*)
      [ -d "$1" ] || die "The folder $1 does not exist in the backup container. Mount the share there, or name its folder in OD_BACKUP_MOUNT."
      # An unmounted share leaves an empty folder behind, and a copy in it would be lost together with the server.
      [ "$(stat -c %d "$1")" != "$(stat -c %d "$backups")" ] || die "The folder $1 is on this server's own disk. Mount the share there."
      echo "$1"
      ;;
    *) die "\"$1\" is neither an s3:// address nor a path that starts with /." ;;
  esac
}

at_exit() { rm -rf "$secrets"; }

# Wait for our turn and for the database and the file store, and write the settings mc needs.
begin() {
  exec 9>"$backups/.lock"
  flock -n 9 || {
    echo "Waiting for another backup, restore or restore test to end."
    flock 9
  }

  # /dev/shm is memory, so the keys never reach a disk.
  secrets=$(mktemp -d -p /dev/shm)
  trap at_exit EXIT
  export MC_CONFIG_DIR=$secrets
  python3 - >"$secrets/config.json" <<'PY'
import json
import os
import sys


def store(url, key, secret):
    return {"url": url, "accessKey": key, "secretKey": secret, "api": "S3v4", "path": "auto"}


env = os.environ
live = store(env["S3_ENDPOINT"], env["AWS_ACCESS_KEY_ID"], env["AWS_SECRET_ACCESS_KEY"])
off = store(
    env.get("OD_BACKUP_S3_ENDPOINT") or "https://s3.amazonaws.com",
    env.get("OD_BACKUP_S3_ACCESS_KEY", ""),
    env.get("OD_BACKUP_S3_SECRET_KEY", ""),
)
json.dump({"version": "10", "aliases": {"live": live, "off": off}}, sys.stdout)
PY

  # timeout leaves a process behind for a second, which must not keep the lock.
  timeout 60 sh -c 'until pg_isready -q; do sleep 1; done' 9>&- || die "The database does not answer."
  timeout 60 mc ready --quiet live >/dev/null 9>&- || die "The file store does not answer."
}
