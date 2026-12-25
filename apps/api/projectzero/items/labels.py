# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.


"""Shared labels and Plane's project copies."""

from collections import defaultdict
from functools import partial

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from projectzero.core import i18n
from projectzero.core.errors import Conflict, Invalid, NotFound, Refused
from projectzero.core.permissions import (
    DEPARTMENT,
    DEPT_STRUCTURE_MANAGE,
    ORGANIZATION,
    ORG_SETTINGS_MANAGE,
    PROJECT,
    PROJECT_READ,
)
from projectzero.items.label_models import LabelLink, SharedLabel
from projectzero.items.second_name_models import SecondName
from projectzero.org import access, changes
from projectzero.org.access import places
from projectzero.org.models import ProjectPlace
from projectzero.org.workspace import the_workspace
from plane.db.models import DraftIssueLabel, IssueLabel, Label
from plane.utils.cache import invalidate_cache_directly


def _scope(label):
    return (DEPARTMENT, label.department_id) if label.department_id else places.ROOT


def _check(user_id, place, *, writing=False):
    kind, _ = places.key(place)
    if kind not in (ORGANIZATION, DEPARTMENT):
        raise Invalid()
    if kind == DEPARTMENT and not access.permissions(user_id, place):
        raise NotFound()
    if writing and not _can(user_id, place):
        raise Refused()


def _can(user_id, place):
    permission = DEPT_STRUCTURE_MANAGE if DEPARTMENT in place else ORG_SETTINGS_MANAGE
    return access.can(user_id, permission, place)


def _describe(scope, names):
    return {"kind": scope[0], "id": None if scope == places.ROOT else scope[1], "label": names[scope]}


def origins(ids):
    sources = {
        str(link.label_id): _scope(link.shared_label)
        for link in LabelLink.objects.filter(label_id__in=ids).select_related("shared_label")
    }
    names = places.names(set(sources.values()), i18n.current_locale())
    return {key: _describe(value, names) for key, value in sources.items() if value in names}


def _name(row):
    return i18n.label(row.name_en, row.name_ar, i18n.current_locale())


def report(user_id, place, rows=None):
    _check(user_id, place)
    if rows is None:
        rows = list(SharedLabel.objects.filter(department_id=place.get(DEPARTMENT)))
    scope = places.key(place)
    owner = _describe(scope, places.names([scope], i18n.current_locale()))
    may_change = _can(user_id, place)
    assignments = IssueLabel.objects.filter(label__pz_shared__shared_label__in=rows)
    if not may_change:
        projects, _ = access.readable(user_id)
        assignments = assignments.filter(issue__project__in=projects)
    counts = dict(
        assignments.values_list("label__pz_shared__shared_label_id")
        .annotate(used=Count("issue_id", distinct=True))
        .order_by()
    )
    can = ["change", "delete"] if may_change else []
    return [
        {
            "id": row.id,
            "name": {"en": row.name_en, "ar": row.name_ar},
            "label": _name(row),
            "color": row.color,
            "scope": owner,
            "used": counts.get(row.id, 0),
            "can": can,
        }
        for row in sorted(rows, key=lambda row: _name(row).casefold())
    ]


def _visible_projects(department_id):
    projects = places.projects()
    if department_id:
        projects = projects.filter(pk__in=ProjectPlace.objects.filter(department_id=department_id).values("project_id"))
    return projects


def _keys(primary, arabic):
    return {name.strip().casefold() for name in (primary, arabic) if name}


def matching_copy(project, name):
    """A newly made project may already have a label in the template, by either of its names."""
    translated = SecondName.objects.filter(kind="label", name_ar__iexact=name).values("thing_id")
    return Label.objects.filter(
        Q(name__iexact=name) | Q(id__in=translated), project=project, pz_shared__isnull=False
    ).first()


def _copies(actor, projects, definitions):
    """Re-use a project's existing ID on either name. Write all new copies and translations in batches."""
    if not projects or not definitions:
        return
    definitions = sorted(definitions, key=lambda item: (item.department_id is not None, item.id))
    keys = set().union(*(_keys(d.name_en, d.name_ar) for d in definitions))
    candidates = Label.objects.filter(project_id__in=projects)
    # Limit the read to matching names, to avoid fetching every other shared label for every project.
    names = Q()
    for key in keys:
        names |= Q(name__iexact=key)
    translated = SecondName.objects.filter(kind="label", thing_id__in=candidates.values("id"))
    arabic = Q()
    for key in keys:
        arabic |= Q(name_ar__iexact=key)
    candidates = candidates.filter(names | Q(pk__in=translated.filter(arabic).values("thing_id")))
    existing = list(candidates.select_for_update(of=("self",)).select_related("pz_shared__shared_label"))
    second = dict(
        SecondName.objects.filter(kind="label", thing_id__in=[item.pk for item in existing]).values_list(
            "thing_id", "name_ar"
        )
    )
    by_name = defaultdict(dict)
    for label in existing:
        for key in _keys(label.name, second.get(label.id)):
            by_name[label.project_id][key] = label
    new, links, replaced, arabic_names = [], [], [], []
    for project in projects:
        found = by_name[project.id]
        for definition in definitions:
            names = _keys(definition.name_en, definition.name_ar)
            matches = {found[key] for key in names if key in found}
            if len(matches) > 1:
                _duplicate()
            label = next(iter(matches), None)
            if label and hasattr(label, "pz_shared"):
                parent = label.pz_shared.shared_label
                if parent == definition or parent.scope_type == ORGANIZATION:
                    continue
                replaced.append(label.pk)
            if not label:
                label = Label(project_id=project.id, workspace_id=project.workspace_id, created_by=actor)
                new.append(label)
            else:
                Label.objects.filter(pk=label.id).update(
                    name=definition.name_en or definition.name_ar,
                    color=definition.color,
                    updated_by=actor,
                    updated_at=timezone.now(),
                )
                SecondName.objects.filter(kind="label", thing_id=label.id).delete()
            label.name, label.color = definition.name_en or definition.name_ar, definition.color
            if definition.name_en and definition.name_ar:
                arabic_names.append(SecondName(kind="label", thing_id=label.pk, name_ar=definition.name_ar))
            links.append(LabelLink(label=label, shared_label=definition))
            for key in names:
                found[key] = label
    Label.objects.bulk_create(new)
    LabelLink.objects.filter(label_id__in=replaced).delete()
    LabelLink.objects.bulk_create(links)
    SecondName.objects.bulk_create(arabic_names)


def refresh():
    """Plane keeps the list of labels for two hours. Call it in the transaction that changes them."""
    slug = the_workspace().slug
    transaction.on_commit(
        partial(invalidate_cache_directly, path=f"/api/workspaces/{slug}/labels/", user=False, multiple=True),
        robust=True,
    )


def _offered(department_id):
    return list(SharedLabel.objects.filter(Q(department=None) | Q(department_id=department_id)).order_by("id"))


def initialize(actor, project, department_id):
    offered = _offered(department_id)
    if offered:
        _copies(actor, [project], offered)
        refresh()


def _restore_departments(actor, previous):
    # An organization label of the same name takes precedence. If it goes, the department copy can appear again.
    for definition in SharedLabel.objects.filter(scope_type=DEPARTMENT):
        if previous & _keys(definition.name_en, definition.name_ar):
            projects = _visible_projects(definition.department_id)
            _copies(actor, list(projects.only("id", "workspace_id")), [definition])


def _duplicate():
    raise Invalid("duplicate_label", message_key="labels.duplicate_label")


def _one(user_id, pk):
    definition = SharedLabel.objects.select_for_update().filter(pk=pk).first()
    if not definition:
        raise NotFound()
    _check(user_id, dict([_scope(definition)]), writing=True)
    return definition


@transaction.atomic
def write(actor, data, *, place=None, pk=None):
    # Serialize with project creation and moves so a concurrent project never misses a definition.
    changes.wait_for_others()
    if pk:
        row = _one(actor.id, pk)
        place = dict([_scope(row)])
    else:
        _check(actor.id, place, writing=True)
        row = SharedLabel(scope_type=places.key(place)[0], department_id=place.get(DEPARTMENT))
    previous = _keys(row.name_en, row.name_ar) if pk else set()
    if "name" in data:
        row.name_en, row.name_ar = data["name"].get("en", ""), data["name"].get("ar", "")
        if not row.name_en and not row.name_ar:
            raise Invalid()
    row.color = data.get("color", row.color)
    names = _keys(row.name_en, row.name_ar)
    others = SharedLabel.objects.filter(department_id=row.department_id).exclude(pk=row.pk)
    if any(names & _keys(other.name_en, other.name_ar) for other in others):
        _duplicate()
    row.save()
    projects = _visible_projects(row.department_id)
    if pk:
        copies = Label.objects.filter(pz_shared__shared_label=row)
        if (
            Label.objects.filter(project_id__in=copies.values("project_id"), name__iexact=row.name_en or row.name_ar)
            .exclude(pk__in=copies.values("id"))
            .exists()
        ):
            _duplicate()
        if (
            row.name_ar
            and SecondName.objects.filter(
                kind="label",
                name_ar__iexact=row.name_ar,
                thing_id__in=Label.objects.filter(project_id__in=copies.values("project_id"))
                .exclude(pk__in=copies.values("id"))
                .values("id"),
            ).exists()
        ):
            _duplicate()
        copies.update(name=row.name_en or row.name_ar, color=row.color, updated_by=actor, updated_at=timezone.now())
        SecondName.objects.filter(kind="label", thing_id__in=copies.values("id")).delete()
        if row.name_ar and row.name_en:
            SecondName.objects.bulk_create(
                SecondName(kind="label", thing_id=id, name_ar=row.name_ar) for id in copies.values_list("id", flat=True)
            )
        projects = projects.exclude(pk__in=copies.values("project_id"))
    _copies(actor, list(projects.only("id", "workspace_id")), [row])
    if not row.department_id and previous - names:
        _restore_departments(actor, previous - names)
    refresh()
    return report(actor.id, place, [row])[0]


@transaction.atomic
def remove(actor, pk, force=False):
    changes.wait_for_others()
    row = _one(actor.id, pk)
    ids = list(Label.objects.select_for_update().filter(pz_shared__shared_label=row).values_list("pk", flat=True))
    associations = IssueLabel.objects.filter(label_id__in=ids)
    count = associations.values("issue_id").distinct().count()
    if count and not force:
        raise Conflict("label_in_use", {"used": count}, message_key="labels.label_in_use")
    associations.delete()
    DraftIssueLabel.objects.filter(label_id__in=ids).delete()
    Label.objects.filter(pk__in=ids).delete()
    row.delete()
    if not row.department_id:
        _restore_departments(actor, _keys(row.name_en, row.name_ar))
    refresh()


def _moving(thing):
    kind, pk = thing
    if kind == PROJECT:
        return places.projects().filter(pk=pk)
    if kind == "folder":
        return places.projects().filter(pk__in=ProjectPlace.objects.filter(folder_id=pk).values("project_id"))
    return places.projects().none()


def moving(user_id, thing, destination):
    projects = list(_moving(thing).order_by("id"))
    if not projects:
        return None
    old = LabelLink.objects.filter(label__project__in=projects, shared_label__scope_type=DEPARTMENT)
    entries = list(old.select_related("label", "shared_label").order_by("label_id"))
    used = set(IssueLabel.objects.filter(label_id__in=old.values("label_id")).values_list("label_id", flat=True))
    used.update(DraftIssueLabel.objects.filter(label_id__in=old.values("label_id")).values_list("label_id", flat=True))
    coming = list(SharedLabel.objects.filter(department_id=destination).order_by("id")) if destination else []
    if coming:
        inherited = set().union(
            *(_keys(row.name_en, row.name_ar) for row in SharedLabel.objects.filter(department=None))
        )
        coming = [row for row in coming if not inherited & _keys(row.name_en, row.name_ar)]
    if not entries and not coming:
        return None
    result = {"stay": [], "go": [], "arrive": []}
    for project in projects:
        if not access.can(user_id, PROJECT_READ, {PROJECT: project.id}):
            raise Refused()
        home = {"project": {"id": project.id, "label": project.name}}
        for entry in entries:
            if entry.label.project_id == project.pk:
                key = "stay" if entry.label_id in used else "go"
                result[key].append(home | {"id": entry.label_id, "label": _name(entry.shared_label)})
        for new in coming:
            result["arrive"].append(home | {"id": new.id, "label": _name(new)})
    return result


def apply_move(actor, thing, destination, review):
    removed = [item["id"] for item in review["go"]]
    retained = [item["id"] for item in review["stay"]]
    LabelLink.objects.filter(label_id__in=removed + retained).delete()
    Label.objects.filter(pk__in=removed).delete()
    _copies(actor, list(_moving(thing)), _offered(destination))
    refresh()
