# SPDX-License-Identifier: AGPL-3.0-only

"""The samples of a new organization showed pictures from servers of others. Whoever opened one told that server.

The pictures leave the samples, and every copy made of them: old versions of a text, comments, docs and templates.
"""

import json
import re

from django.db import migrations
from psycopg.types.json import Jsonb

COVER = "https://images.unsplash.com/photo-1691230995681-480d86cbc135"
HOST = "media.docs.plane.so"
PICTURE = re.compile(rf'<image-component\b[^>]*src="https://{re.escape(HOST)}[^>]*>\s*</image-component>')
TEXTS = {
    "issues": "description",
    "draft_issues": "description",
    "issue_description_versions": "description",
    "descriptions": "description",
    "description_versions": "description",
    "pages": "description",
    "page_versions": "description",
    "issue_comments": "comment",
}
TEMPLATES = {"pz_proj_template": "draft", "pz_proj_template_version": "payload"}


def _is_picture(value):
    attrs = value.get("attrs") if isinstance(value, dict) else None
    return isinstance(attrs, dict) and HOST in str(attrs.get("src"))


def clean(value):
    if isinstance(value, str):
        return PICTURE.sub("", value)
    if isinstance(value, list):
        return [clean(part) for part in value if not _is_picture(part)]
    if isinstance(value, dict):
        return {key: clean(part) for key, part in value.items()}
    return value


def forwards(apps, schema_editor):
    projects = apps.get_model("db", "Project")._base_manager
    projects.filter(cover_image__startswith=COVER).update(cover_image="")
    columns = [(table, name + end) for table, name in TEXTS.items() for end in ("_html", "_json")]
    with schema_editor.connection.cursor() as cursor:
        # A new installation has not made the tables of templates yet.
        existing = set(schema_editor.connection.introspection.table_names(cursor))
        for table, column in [*columns, *TEMPLATES.items()]:
            if table not in existing:
                continue
            cursor.execute(f"SELECT id, {column} FROM {table} WHERE {column}::text LIKE %s", [f"%{HOST}%"])
            is_text = column.endswith("_html")
            for id, value in cursor.fetchall():
                value = clean(value) if is_text else Jsonb(clean(json.loads(value)))
                cursor.execute(f"UPDATE {table} SET {column} = %s WHERE id = %s", [value, id])


class Migration(migrations.Migration):
    dependencies = [
        ("db", "0125_reset_project_deploy_board_identity"),
        ("pz_core", "0010_email_rules"),
    ]
    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
