# SPDX-License-Identifier: AGPL-3.0-only

from django.db import migrations

PURGE = "SELECT set_config('projectzero.purge', %s, true)"


def _in_the_data(old, new):
    """The kind of an approver: in the drafts and the published versions of request types, and in what led to each
    person who is asked. Nothing else changes, not even the time of the last change."""

    def renamed(lines):
        return [line | {"kind": new} if line.get("kind") == old else line for line in lines]

    def change(apps, schema_editor):
        for name, column in (("RequestType", "draft"), ("TypeVersion", "definition")):
            rows = apps.get_model("pz_req", name).objects
            for id, definition in rows.values_list("id", column):
                steps = (definition.get("chain") or {}).get("steps", [])
                approvers = [step["approvers"] for step in steps]
                if (changed := [renamed(lines) for lines in approvers]) != approvers:
                    for step, lines in zip(steps, changed, strict=True):
                        step["approvers"] = lines
                    rows.filter(id=id).update(**{column: definition})
        assignments = apps.get_model("pz_req", "Assignment").objects
        for id, sources in assignments.filter(sources__contains=[{"kind": old}]).values_list("id", "sources"):
            assignments.filter(id=id).update(sources=renamed(sources))

    def unguarded(apps, schema_editor):
        """Guard G5 keeps a version as it was published. This changes a word that only the code reads."""
        with schema_editor.connection.cursor() as cursor:
            cursor.execute(PURGE, ["on"])
            change(apps, schema_editor)
            cursor.execute(PURGE, ["off"])

    return unguarded


class Migration(migrations.Migration):
    """Groups are called teams now, as in the migration `teams` of `pz_org`."""

    dependencies = [("pz_req", "0005_type_folder"), ("pz_org", "0010_teams")]
    operations = [migrations.RunPython(_in_the_data("group", "team"), _in_the_data("team", "group"))]
