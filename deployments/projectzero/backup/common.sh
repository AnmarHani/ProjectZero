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

check_share() {
  [ -d "$1" ] || die "The folder $1 does not exist in the backup container. Mount the share there, or name its folder in PZ_BACKUP_MOUNT."
  # An unmounted share leaves an empty folder behind, and a copy in it would be lost together with the server.
  [ "$(stat -c %d "$1")" != "$(stat -c %d "$backups")" ] || die "The folder $1 is on this server's own disk. Mount the share there."
}

# From here on, rclone reads and writes the folder at an s3:// address or a path as "off:", and as "sealed:" what is
# encrypted in it.
open_place() {
  local bucket
  case "$1" in
    s3://?*)
      export RCLONE_CONFIG_OFF_REMOTE=store:${1#s3://}
      # Many stores answer only to the name of their region. mc finds it out, rclone does not.
      bucket=${1#s3://}
      RCLONE_CONFIG_STORE_REGION=$(mc stat --json "off/${bucket%%/*}" 2>/dev/null |
        sed -nE 's/.*"(location|Region)":"([^"]+)".*/\2/p') || true
      export RCLONE_CONFIG_STORE_REGION
      # A dot in the name of a bucket does not go into the name of a server, because no certificate covers it.
      [[ ${bucket%%/*} != *.* ]] || export RCLONE_CONFIG_STORE_FORCE_PATH_STYLE=true
      ;;
    /*) export RCLONE_CONFIG_OFF_REMOTE=$1 ;;
    *) die "\"$1\" is neither an s3:// address nor a path that starts with /." ;;
  esac
}

# rclone copy, which says why it failed in one line. What it has to say about each file can fill the log, and their names
# can say something about a private request.
copy() {
  rclone copy "$@" 2>"$secrets/error" && return
  tail -n 1 "$secrets/error" | sed -E 's/"https?:[^"]*"/the store/' >&2
  return 1
}

# Where an encrypted copy keeps a file whose own name is too long for it.
short_name() { echo "long-names/$(printf %s "$1" | sha256sum | cut -c1-64)"; }

at_exit() { rm -rf "$secrets"; }

# Wait for our turn and for the database and the file store, and make the settings mc and rclone need.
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
    env.get("PZ_BACKUP_S3_ENDPOINT") or "https://s3.amazonaws.com",
    env.get("PZ_BACKUP_S3_ACCESS_KEY", ""),
    env.get("PZ_BACKUP_S3_SECRET_KEY", ""),
)
json.dump({"version": "10", "aliases": {"live": live, "off": off}}, sys.stdout)
PY

  # rclone takes its settings from the environment and writes none down. Files are compared by name and size, as mc
  # does it: a file never changes under the same name.
  export RCLONE_CONFIG=/dev/null RCLONE_LOG_LEVEL=ERROR
  export RCLONE_SIZE_ONLY=true RCLONE_USE_SERVER_MODTIME=true RCLONE_LOCAL_NO_SET_MODTIME=true
  export RCLONE_CONFIG_LIVE_TYPE=s3 RCLONE_CONFIG_LIVE_PROVIDER=Other RCLONE_CONFIG_LIVE_ENDPOINT=$S3_ENDPOINT
  export RCLONE_CONFIG_LIVE_ACCESS_KEY_ID=$AWS_ACCESS_KEY_ID RCLONE_CONFIG_LIVE_SECRET_ACCESS_KEY=$AWS_SECRET_ACCESS_KEY
  export RCLONE_CONFIG_STORE_TYPE=s3 RCLONE_CONFIG_STORE_PROVIDER=Other RCLONE_CONFIG_STORE_NO_CHECK_BUCKET=true
  export RCLONE_CONFIG_STORE_ENDPOINT=${PZ_BACKUP_S3_ENDPOINT:-https://s3.amazonaws.com}
  export RCLONE_CONFIG_STORE_ACCESS_KEY_ID=${PZ_BACKUP_S3_ACCESS_KEY:-}
  export RCLONE_CONFIG_STORE_SECRET_ACCESS_KEY=${PZ_BACKUP_S3_SECRET_KEY:-}
  # These differ from the others, as mc knows by itself. At Amazon rclone finds the address by the region.
  case "$RCLONE_CONFIG_STORE_ENDPOINT" in
    https://s3.amazonaws.com* | https://s3.*.amazonaws.com*)
      RCLONE_CONFIG_STORE_PROVIDER=AWS RCLONE_CONFIG_STORE_ENDPOINT= ;;
    *.googleapis.com*) RCLONE_CONFIG_STORE_PROVIDER=GCS ;;
    *.aliyuncs.com*) RCLONE_CONFIG_STORE_PROVIDER=Alibaba ;;
  esac
  export RCLONE_CONFIG_OFF_TYPE=alias
  # The folders keep their names: they are dates, and the ids of workspaces.
  export RCLONE_CONFIG_SEALED_TYPE=crypt RCLONE_CONFIG_SEALED_REMOTE=off: RCLONE_CONFIG_SEALED_DIRECTORY_NAME_ENCRYPTION=false
  if [ -n "${PZ_BACKUP_KEY:-}" ]; then
    RCLONE_CONFIG_SEALED_PASSWORD=$(printf %s "$PZ_BACKUP_KEY" | rclone obscure -)
    export RCLONE_CONFIG_SEALED_PASSWORD
  fi

  # timeout leaves a process behind for a second, which must not keep the lock.
  timeout 60 sh -c 'until pg_isready -q; do sleep 1; done' 9>&- || die "The database does not answer."
  timeout 60 mc ready --quiet live >/dev/null 9>&- || die "The file store does not answer."
}
