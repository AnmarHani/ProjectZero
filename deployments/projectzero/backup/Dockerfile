# SPDX-License-Identifier: AGPL-3.0-only
# The same two images as plane-db and plane-minio in the root docker-compose.yml. Change them together: pg_dump
# refuses a database that is newer than itself.
FROM docker.io/pgsty/silo:RELEASE.2026-12-16T00-00-00Z AS store

FROM postgres:15.20-alpine
RUN apk add --no-cache python3 py3-psycopg rclone
COPY --from=store /usr/bin/mcli /usr/local/bin/mc
COPY --chmod=755 common.sh schedule.sh backup.sh restore-inside.sh restore-test.sh record_run.py check_files.py \
  /usr/local/bin/
# What the database image sets for a running database does not stop a shell.
STOPSIGNAL SIGTERM
ENTRYPOINT []
CMD ["schedule.sh"]
