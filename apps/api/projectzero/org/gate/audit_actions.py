# SPDX-License-Identifier: AGPL-3.0-only

"""What the log says about a change made through a view of Plane.

Each function runs before the view and returns a function that runs after it, with the view's answer, and gives the
entries to write. Both run in the transaction of the change.
"""

from django.utils import timezone

from projectzero.core import audit
from plane.db.models import ExporterHistory, Issue, Project
from plane.license.models import InstanceConfiguration

audit.register_action("project.deleted", "project")
audit.register_action("project.settings_changed", "project", keys=("settings",))
audit.register_action("work_item.deleted", "work_item")
audit.register_action("export.requested", "export", keys=("format", "projects", "person", "rows"))
audit.register_action("instance.configuration_changed", "instance", keys=("keys",))


def _project_deleted(request, kwargs):
    project = Project.objects.filter(pk=kwargs["pk"]).values("id", "identifier").first()
    return lambda response: [
        {"target_id": project["id"], "target_ref": project["identifier"], "project_id": project["id"]}
    ]


def _project_settings_changed(request, kwargs):
    row = Project.objects.filter(pk=kwargs["pk"]).values()
    before = row.get()

    def entries(response):
        after = row.all().get()
        # Names only: a description or a name is content.
        changed = sorted(key for key in after if after[key] != before[key] and not key.startswith("updated_"))
        if changed:
            yield {
                "target_id": after["id"],
                "target_ref": after["identifier"],
                "project_id": after["id"],
                "after": {"settings": changed},
            }

    return entries


def _work_items_deleted(request, kwargs):
    started = timezone.now()

    def entries(response):
        ids = [kwargs["pk"]] if "pk" in kwargs else response.renderer_context["request"].data.get("issue_ids")
        # Plane marks a deleted item and keeps the row. What it did not delete is not recorded.
        deleted = Issue.all_objects.filter(project_id=kwargs["project_id"], pk__in=ids, deleted_at__gte=started)
        for item_id, code, number in deleted.values_list("id", "project__identifier", "sequence_id"):
            yield {"target_id": item_id, "target_ref": f"{code}-{number}", "project_id": kwargs["project_id"]}

    return entries


def _export_requested(request, kwargs):
    if person := kwargs.get("user_id"):
        return lambda response: [{"after": {"format": "csv", "person": person}}]

    def entries(response):
        export = ExporterHistory.objects.filter(initiated_by=request.user).latest("created_at")
        yield {"target_id": export.id, "after": {"format": export.provider, "projects": export.project}}

    return entries


def _configuration_changed(request, kwargs):
    # Two people who save at once take turns, so that no password ends up beside the server of the other.
    rows = InstanceConfiguration.objects.select_for_update().values_list("key", "value")
    before = dict(rows)

    def entries(response):
        changed = sorted(key for key, value in rows.all() if value != before.get(key))
        if changed:
            yield {"after": {"keys": changed}}

    return entries


DESCRIBE = {
    "project.deleted": _project_deleted,
    "project.settings_changed": _project_settings_changed,
    "work_item.deleted": _work_items_deleted,
    "export.requested": _export_requested,
    "instance.configuration_changed": _configuration_changed,
}
