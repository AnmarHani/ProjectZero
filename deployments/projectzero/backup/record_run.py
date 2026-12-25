#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Write down how a backup or a restore test went. The connection comes from the environment, as for psql.

record_run.py backup|restore_test <start, in seconds since 1970> ok|failed <one line of detail>
"""

import sys

import psycopg

kind, started, result, detail = sys.argv[1:]
try:
    with psycopg.connect("", connect_timeout=10) as db:
        db.execute(
            "INSERT INTO pz_core_backup_run (id, created_at, updated_at, kind, started_at, finished_at, ok, detail)"
            " VALUES (gen_random_uuid(), now(), now(), %s, to_timestamp(%s), now(), %s, %s)",
            (kind, int(started), result == "ok", detail),
        )
except psycopg.Error as error:
    sys.exit(f"The result could not be written to the database: {error}")
