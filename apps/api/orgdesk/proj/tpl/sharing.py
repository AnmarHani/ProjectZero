# SPDX-License-Identifier: AGPL-3.0-only

"""Who sees a template and who may change it (design 11.14, "Who sees a template").

A template gives nobody access to anything. Whoever uses one creates only what they may create by hand.
"""

from django.db.models import Q

from orgdesk.core import audit, i18n
from orgdesk.core.errors import NotFound
from orgdesk.core.permissions import (
    DEPARTMENT,
    DEPT_SETTINGS_MANAGE,
    ORG_SETTINGS_MANAGE,
    ORGANIZATION,
    PROJECT,
    PROJECT_ITEMS_WRITE,
    PROJECT_MANAGE,
)
from orgdesk.org import access, audience
from orgdesk.org.access import places, usage
from orgdesk.org.models import Department, Folder, ProjectPlace
from orgdesk.proj.template_models import Template, TemplatePlace

Kind = TemplatePlace.PlaceType
FOLDER = Kind.FOLDER

SHARED_KEYS = ("audience_id", "organization", "departments", "folders", "projects")
audit.register_action("template.shared", "template", keys=SHARED_KEYS)
audit.register_action("template.deleted", "template")


def readable_places(user_id):
    """The rows of `TemplatePlace` that hold a project or list the person may read."""
    projects = list(access.readable(user_id)[0].values_list("id", flat=True))
    if not projects:
        return Q(pk__in=[])
    placed = ProjectPlace.objects.filter(project__in=projects)
    return (
        Q(place_type=Kind.ORGANIZATION)
        | Q(project__in=projects)
        | Q(department__in=placed.exclude(department=None).values("department"))
        | Q(folder__in=placed.exclude(folder=None).values("folder"))
    )


def visible_to(user_id):
    """Its owner, its audience, readers of a project or list inside a place it is shared with, and for an example
    that is not hidden, everybody. Org admins see no more than others."""
    shared = TemplatePlace.objects.filter(readable_places(user_id)).values("template")
    return Template.objects.filter(
        Q(owner=user_id)
        | Q(audience__in=audience.audiences_of(user_id))
        | Q(id__in=shared)
        | Q(example_key__isnull=False, hidden_at=None)
    )


def get_for(user_id, template_id, *, lock=False):
    """One the person may not see does not exist for them."""
    rows = visible_to(user_id).select_related("owner", "current_version")
    if lock:
        rows = rows.select_for_update(of=("self",))
    if found := rows.filter(id=template_id).first():
        return found
    raise NotFound()


def _folder_department(folder_id):
    return Folder.objects.filter(id=folder_id).values_list("department_id", flat=True).first()


def manages(user_id, row):
    """Whether the person looks after the place of this row, and so after what is shared there."""
    match row.place_type:
        case Kind.ORGANIZATION:
            return access.can(user_id, ORG_SETTINGS_MANAGE, {ORGANIZATION: True})
        case Kind.DEPARTMENT:
            return access.can(user_id, DEPT_SETTINGS_MANAGE, {DEPARTMENT: row.department_id})
        case Kind.FOLDER:
            return access.can(user_id, DEPT_SETTINGS_MANAGE, {DEPARTMENT: _folder_department(row.folder_id)})
        case Kind.PROJECT:
            return access.can(user_id, PROJECT_MANAGE, {PROJECT: row.project_id})
    return False


def can_change(user_id, template):
    """Changing, publishing, sharing and deleting: the owner, and those who look after a place it is shared with.
    An example is never changed; it is duplicated."""
    if template.example_key:
        return False
    return template.owner_id == user_id or any(manages(user_id, row) for row in template.places.all())


def may_share_to(user_id, place_type, id):
    """Whether the person may share a template with this place: who may add work items to a project or list, who
    runs a department or a folder's department, and for the organization who manages its settings."""
    match place_type:
        case Kind.ORGANIZATION:
            return access.can(user_id, ORG_SETTINGS_MANAGE, {ORGANIZATION: True})
        case Kind.DEPARTMENT:
            return access.can(user_id, DEPT_SETTINGS_MANAGE, {DEPARTMENT: id})
        case Kind.FOLDER:
            department_id = _folder_department(id)
            return department_id is not None and access.can(user_id, DEPT_SETTINGS_MANAGE, {DEPARTMENT: department_id})
        case Kind.PROJECT:
            return places.projects().filter(id=id).exists() and access.can(user_id, PROJECT_ITEMS_WRITE, {PROJECT: id})
    return False


def key_of(row):
    """(kind, ID) of a place row, the ID as text. The organization has the ID None."""
    return row.place_type, row.department_id or row.folder_id or row.project_id


def snapshot(template):
    """What the audit log keeps of the sharing: IDs only."""
    rows = [key_of(row) for row in template.places.all()]
    return {
        "audience_id": template.audience_id and str(template.audience_id),
        "organization": any(kind == Kind.ORGANIZATION for kind, _ in rows),
        "departments": sorted(str(id) for kind, id in rows if kind == Kind.DEPARTMENT),
        "folders": sorted(str(id) for kind, id in rows if kind == Kind.FOLDER),
        "projects": sorted(str(id) for kind, id in rows if kind == Kind.PROJECT),
    }


def share(user, template, entries, wanted):
    """Inside `changes.change`, because audiences are written there. `wanted` is `[(kind, ID)]`; a place that is added
    needs the right of `may_share_to`, and one the person may not share with does not exist for them."""
    before = snapshot(template)
    held = {key_of(row): row for row in template.places.all()}
    wanted = {(kind, None if kind == Kind.ORGANIZATION else str(id)) for kind, id in wanted}
    held = {(kind, id and str(id)): row for (kind, id), row in held.items()}
    for kind, id in wanted - held.keys():
        if not may_share_to(user.id, kind, id):
            raise NotFound()
        column = {} if kind == Kind.ORGANIZATION else {f"{kind}_id": id}
        TemplatePlace.objects.create(template=template, place_type=kind, **column)
    for key in held.keys() - wanted:
        held[key].delete()
    template.audience = audience.make(entries) if entries else None
    template.save(update_fields=["audience", "updated_at"])
    after = snapshot(template)
    if after != before:
        audit.record("template.shared", actor=user, target_id=template.id, before=before, after=after)


def is_shared(template):
    return template.audience_id is not None or template.places.exists()


def place_labels(rows, locale):
    """{(kind, ID): what it is called}, in a few queries for any number of rows."""
    rows = list(rows)
    wanted = {kind: {id for each, id in map(key_of, rows) if each == kind} for kind in Kind.values}
    found = {(Kind.ORGANIZATION, None): i18n.t("access.organization", locale)}
    for kind, model in ((Kind.DEPARTMENT, Department), (Kind.FOLDER, Folder)):
        for each in model.objects.filter(id__in=wanted[kind]).labelled(locale):
            found[kind, each.id] = each.label
    for project_id, name in places.projects().filter(id__in=wanted[Kind.PROJECT]).values_list("id", "name"):
        found[Kind.PROJECT, project_id] = name
    return found


@usage.register_source
def _uses(team):
    """One line for all templates shared with the team. Which templates they are is for those who see them."""
    if Template.objects.filter(audience__entries__team=team).exists():
        yield {"kind": "template", "place": {ORGANIZATION: True}, "role": i18n.t("templates.team_can_use")}
