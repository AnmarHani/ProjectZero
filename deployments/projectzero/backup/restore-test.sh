#!/bin/bash
# SPDX-License-Identifier: AGPL-3.0-only
# Restore the newest backup into a scratch database and compare it with the live system.
# docs/backup-and-restore.md shows how to run it.
#
# The scratch database is a server of its own inside this container, reached through a socket in a new folder. The
# live database is only read, apart from the one row record_run.py writes at the end.
. /usr/local/bin/common.sh

started=$(date +%s)
detail="the database or the file store did not answer"
scratch=

# Starts from an empty environment, so no setting of the live database can reach these commands.
in_scratch() { env -i PATH="$PATH" PGTZ=UTC PGHOST="$scratch" PGUSER=postgres PGDATABASE=restored "$@"; }
live() { PGOPTIONS='-c default_transaction_read_only=on' PGTZ=UTC psql -XAt -v ON_ERROR_STOP=1 -c "$1" </dev/null; }

at_exit() {
  local status=$? result=failed
  [ "$status" != 0 ] || result=ok
  if [ -n "$scratch" ]; then
    in_scratch gosu postgres pg_ctl stop --pgdata="$scratch/data" --mode=immediate --silent || true
    rm -rf "$scratch"
  fi
  rm -rf "$secrets"
  echo "Restore test: $result, $detail"
  record_run.py restore_test "$started" "$result" "$detail" || status=1
  exit "$status"
}
begin

detail="there is no backup to test"
backup=$(dated_folders | tail -1)
[ -n "$backup" ]
name=${backup##*/}

detail="the scratch database could not be started"
scratch=$(mktemp -d /var/lib/postgresql/scratch.XXXXXX)
chown postgres "$scratch"
in_scratch gosu postgres initdb --pgdata="$scratch/data" --auth=trust --encoding=UTF8 --locale=C --no-sync \
  >"$scratch/initdb" 2>&1 || { cat "$scratch/initdb" >&2; exit 1; }
in_scratch gosu postgres pg_ctl start --pgdata="$scratch/data" --wait --silent --log="$scratch/log" \
  -o "-c listen_addresses='' -c unix_socket_directories=$scratch -c shared_buffers=64MB -c fsync=off" 9>&-
in_scratch createdb restored

detail="$name: the database could not be restored"
in_scratch pg_restore --exit-on-error --no-owner --no-acl --dbname=restored "$backup/database.dump"

problems=()
detail="$name: the comparison with the live system could not be finished"

tables=0
wrong=
while IFS=$'\t' read -r table rows; do
  tables=$((tables + 1))
  found=$(in_scratch psql -XAt -c "SELECT count(*) FROM $table" </dev/null) || found=none
  [ "$found" = "$rows" ] || wrong="$wrong $table"
done <"$backup/tables"
[ "$tables" -gt 0 ] || wrong=" no table was counted"
[ -z "$wrong" ] || problems+=("row counts:$wrong")

# Audit entries are never changed, so the newest one in the backup must be in the live log, word for word, and the
# live log may have no other from before the backup. A minute is left for entries that were being written just then.
newest=$(in_scratch psql -XAt -c "SELECT coalesce(max(id), 0) FROM pz_core_audit")
entry="SELECT md5(a::text) FROM pz_core_audit a WHERE id = $newest"
[ "$(in_scratch psql -XAt -c "$entry")" = "$(live "$entry")" ] || problems+=("audit log: the newest entry differs")
later="SELECT count(*) FROM pz_core_audit WHERE id > $newest
  AND at < to_timestamp('$name', 'YYYY-MM-DD_HH24MISS') - interval '1 minute'"
[ "$(live "$later")" = 0 ] || problems+=("audit log: entries from before the backup are missing")

files=$(check_files.py --before "$name" --checksums 10 "live:$AWS_S3_BUCKET_NAME" "$backup/files" 2>&1) || problems+=("file check: $files")

if [ ${#problems[@]} -gt 0 ]; then
  detail="$name: $(printf '%s; ' "${problems[@]}")"
  detail=${detail%; }
  exit 1
fi
detail="$name restored, $tables tables, the newest audit entry and $files match"
