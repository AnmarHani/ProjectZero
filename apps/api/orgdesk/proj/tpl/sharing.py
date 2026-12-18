# SPDX-License-Identifier: AGPL-3.0-only

"""Who sees a template and who may change it (design 11.14, "Who sees a template").

A template gives nobody access to anything. Whoever uses one creates only what they may create by hand.
"""

import uuid

from django.db.models import Q
from django.utils import timezone

from orgdesk.core import audit, i18n, notify
from orgdesk.core.errors import NotFound
from orgdesk.core.permissions import (
    DEPARTMENT,
    DEPT_SETTINGS_MANAGE,
    ORG_SETTINGS_MANAGE,
    ORGANIZATION,
    PROJECT,
    PROJECT_ITEMS_WRITE,
    PROJECT_MANAGE,
    PROJECT_READ,
)
from orgdesk.org import access, audience
from orgdesk.org.access import places, usage
from orgdesk.org.models import Department, Folder, ProjectPlace
from orgdesk.proj.template_models import Template, TemplatePlace
from plane.db.models import User

Kind = TemplatePlace.PlaceType
FOLDER = Kind.FOLDER

SHARED_KEYS = ("audience_id", "organization", "departments", "folders", "projects")
audit.register_action("template.shared", "template", keys=SHARED_KEYS)
audit.register_action("template.deleted", "template")
# FR-24.51: the managers of the project a template was saved from, when it reaches people who cannot open it.
SHARED_OUTSIDE = "template.shared_outside"
notify.register_kind(SHARED_OUTSIDE, about_item=False)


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


def visible_to(user_id, *, hidden_examples=False):
    """Its owner, its audience, readers of a project or list inside a place it is shared with, and for an example
    that is not hidden, everybody. Org admins see no more than others, but for the hidden examples they list to show
    them again."""
    shared = TemplatePlace.objects.filter(readable_places(user_id)).values("template")
    examples = Q(example_key__isnull=False) if hidden_examples else Q(example_key__isnull=False, hidden_at=None)
    return Template.objects.filter(
        Q(owner=user_id) | Q(audience__in=audience.audiences_of(user_id)) | Q(id__in=shared) | examples
    )


def hides_examples(user_id):
    """Who may hide an example from everybody, and show it again (FR-24.65)."""
    return access.can(user_id, ORG_SETTINGS_MANAGE, {ORGANIZATION: True})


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
        _tell_source_managers(user, template)


def reach(template):
    """How far the template reaches, for whoever may share it (design 8.24, the sharing chip): everyone, when its
    audience holds "everyone" or it is offered in the organization; otherwise how many other active people its audience
    holds, and in how many places it is offered. Nobody else learns this, as nobody else learns who has it."""
    entries = list(template.audience.entries.all()) if template.audience_id else []
    rows = list(template.places.all())
    if any(entry.kind == audience.Kind.EVERYONE for entry in entries) or any(
        row.place_type == Kind.ORGANIZATION for row in rows
    ):
        return {"everyone": True, "people": 0, "places": len(rows)}
    people = len(audience.members(template.audience_id) - {template.owner_id}) if entries else 0
    return {"everyone": False, "people": people, "places": len(rows)}


def what_sharing_shows(user_id, template):
    """For whoever may share the template (design 11.14, "Sharing"): the project it was saved from, whose managers are
    told when it reaches people who cannot open that project, named only to who can open it; and the people it sets
    by name, whom everyone it is shared with will see, in the published version or the draft."""
    source = None
    if template.source_project_id and places.projects().filter(id=template.source_project_id).exists():
        readable = access.readable(user_id)[0].filter(id=template.source_project_id).values("id", "name").first()
        source = readable or {"id": None, "name": None}
    ids = set()
    version = template.current_version
    for content in (version and version.payload, template.draft):
        _named(content, ids)
    people = User.objects.filter(id__in=ids).order_by("display_name", "id").values("id", "display_name")
    return {"source_project": source, "named_people": list(people)}


def _named(value, ids):
    """Adds to IDS each person set by name, `{"user": ID}`, anywhere in a payload."""
    if isinstance(value, dict):
        if set(value) == {"user"} and isinstance(value["user"], str):
            try:
                ids.add(uuid.UUID(value["user"]))
            except ValueError:
                pass
            return
        for inner in value.values():
            _named(inner, ids)
    elif isinstance(value, list):
        for inner in value:
            _named(inner, ids)


def _tell_source_managers(user, template):
    """One notice for each change of sharing that lets somebody who cannot open the project the template was saved
    from read it (FR-24.51): who shared it, with whom, and how many work items it holds. The template's name stays
    with those who see the template."""
    source = places.projects().filter(id=template.source_project_id).first() if template.source_project_id else None
    if source is None or not _reaches_outside(template, source.id):
        return
    managers = _holders(PROJECT_MANAGE, source.id) - {user.id}
    template.told_managers_at = timezone.now()
    template.save(update_fields=["told_managers_at", "updated_at"])
    if not managers:
        return
    version = template.current_version
    count = (version.counts.get("items") if version else None) or 0
    by_locale = {}
    for person in User.objects.filter(id__in=managers, is_active=True).select_related("profile"):
        by_locale.setdefault(i18n.locale_of(person), []).append(person.id)
    for locale, people in by_locale.items():
        notify.send(
            SHARED_OUTSIDE,
            people,
            place={"project": str(source.id)},
            title_key="templates.notice.shared_outside_title",
            text_key="templates.notice.shared_outside_text",
            params={"who": user.display_name, "project": source.name, "whom": _whom(template, locale), "count": count},
        )


def _holders(permission, project_id):
    """Who holds the permission in the project, given there, in its department or in the organization."""
    placed = ProjectPlace.objects.filter(project=project_id).values_list("department", flat=True).first()
    where = [{PROJECT: project_id}, {ORGANIZATION: True}, *([{DEPARTMENT: placed}] if placed else [])]
    found = set().union(*(access.holders(permission, place) for place in where))
    return {person for person in found if access.can(person, permission, {PROJECT: project_id})}


def _reaches_outside(template, project_id):
    """Whether its audience, or a project or list inside a place it is shared with, holds somebody who cannot read the
    project."""
    reached = audience.members(template.audience_id) if template.audience_id else set()
    inside = set()
    for kind, id in map(key_of, template.places.all()):
        if kind == Kind.ORGANIZATION:
            inside |= set(places.projects().values_list("id", flat=True))
        elif kind == Kind.PROJECT:
            inside.add(id)
        else:
            column = "department" if kind == Kind.DEPARTMENT else "folder"
            inside |= set(ProjectPlace.objects.filter(**{column: id}).values_list("project", flat=True))
    for project in inside - {project_id}:
        reached |= _holders(PROJECT_READ, project)
    readers = _holders(PROJECT_READ, project_id)
    return any(not access.can(person, PROJECT_READ, {PROJECT: project_id}) for person in reached - readers)


def _whom(template, locale):
    """The audience and the places, by what each is called."""
    names = []
    if template.audience_id:
        entries = template.audience.entries.select_related("user", "team", "department")
        for entry in entries:
            if entry.kind == "everyone":
                names.append(i18n.t("access.everyone", locale))
            elif entry.user:
                names.append(entry.user.display_name)
            else:
                found = entry.team or entry.department
                names.append(i18n.label(found.name_en, found.name_ar, locale))
    names.sort()
    rows = list(template.places.all())
    labels = place_labels(rows, locale)
    names += sorted(labels[key_of(row)] for row in rows if key_of(row) in labels)
    return ("، " if locale == "ar" else ", ").join(names)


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
