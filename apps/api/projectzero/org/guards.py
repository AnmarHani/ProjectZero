# SPDX-License-Identifier: AGPL-3.0-only

"""Rules the database enforces itself, so that a forgotten check gives an error instead of a leak.

Each guard is one file in `projectzero/core/sql/`, applied by a migration. What removes it follows `-- down:`.
"""

from pathlib import Path

SQL = Path(__file__).parent.parent / "core" / "sql"


def apply_sql(schema_editor, name):
    _run(schema_editor, name, 0)


def revert_sql(schema_editor, name):
    _run(schema_editor, name, 1)


def _run(schema_editor, name, part):
    # PostgreSQL does not change a table while references written in the same transaction are still unchecked.
    schema_editor.execute("SET CONSTRAINTS ALL IMMEDIATE")
    schema_editor.execute((SQL / f"{name}.sql").read_text().split("-- down:")[part], params=None)
