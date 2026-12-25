# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The only metadata the dashboards provider may see, and the same boundary on its answer."""

from django.utils import timezone

from projectzero.core import i18n
from projectzero.core.errors import NotFound
from projectzero.core.permissions import (
    DEPARTMENT,
    DEPT_REQUESTS_READ_ALL,
    DEPT_REQUESTS_RESOLVE,
    DEPT_TYPES_MANAGE,
    ORGANIZATION,
    PROJECT,
    TYPE_REQUEST,
    TYPE_REQUESTS_READ,
)
from projectzero.ins import compile, dashboards, kinds_more, sources, spec
from projectzero.items import field_access
from projectzero.org import access, tree
from projectzero.org.access import scoped
from projectzero.req import scope as req_scope
from projectzero.req.models import RequestType

# The provider writes neither notes nor plans. Those need choices that a description does not give.
KINDS = tuple(kind for kind in spec.KINDS if kind not in ("group", "text", *spec.PLANNING))
DEPARTMENT_SOURCES = ("requests", "pending_approvals", "approval_steps", "service_targets", "request_ratings")
TYPE_PERMISSIONS = (TYPE_REQUEST, TYPE_REQUESTS_READ, DEPT_REQUESTS_READ_ALL, DEPT_REQUESTS_RESOLVE, DEPT_TYPES_MANAGE)


def _nodes(rows):
    for row in rows:
        if row["kind"] == "folder":
            yield from row["children"]
        else:
            yield row


def _fields(fields, locale):
    return {
        f"customproperty_{field.id}": {"name": i18n.label(field.name_en, field.name_ar, locale), "type": field.type}
        for field in fields
    }


def visible(user_id, locale, scope):
    """Project names from the same tree as the picker. Never serialize a node, field config or request form."""
    places = tree.of(user_id)
    project, department = scope.get("project_id"), scope.get("department_id")
    projects, departments, request_types, custom = {}, {}, {}, {}
    if not department:
        rows = [*places["projects"], *(row for dept in places["departments"] for row in dept["children"])]
        projects = {
            str(row["id"]): row["label"]
            for row in _nodes(rows)
            if row["kind"] in ("project", "list") and (not project or row["id"] == project)
        }
        if project and not projects:
            raise NotFound()
        if projects:
            fields = (
                field_access.visible_fields(user_id, {PROJECT: project})
                if project
                else field_access.visible_everywhere(user_id)
            )
            custom["work_items"] = _fields(
                (f for f in fields.values() if f.scope_type == ORGANIZATION or str(f.project_id) in projects), locale
            )
    if not project:
        departments = {
            str(row["id"]): row["label"] for row in places["departments"] if not department or row["id"] == department
        }
        type_ids = set().union(*(access.types_with(user_id, permission) for permission in TYPE_PERMISSIONS))
        types = RequestType.objects.filter(id__in=type_ids, state=RequestType.State.PUBLISHED)
        if department:
            types = types.filter(department=department)
        for pk, dept, en, ar, dep_en, dep_ar in types.values_list(
            "id",
            "department_id",
            "item_type__name_en",
            "item_type__name_ar",
            "department__name_en",
            "department__name_ar",
        ):
            departments[str(dept)] = i18n.label(dep_en, dep_ar, locale)
            request_types[str(pk)] = {"name": i18n.label(en, ar, locale), "department": str(dept)}
        if department and not departments:
            raise NotFound()
        # The request compiler supplies published question labels. A raw Field can have an unpublished name.
        fields = req_scope.visible_fields(user_id)
        if department:
            ids = {str(f.id) for f in field_access.fields_at({DEPARTMENT: department})}
            fields = {key: value for key, value in fields.items() if key in ids}
        custom["requests"] = _fields(fields.values(), locale)
    names = dashboards.PROJECT_SOURCES if project else DEPARTMENT_SOURCES if department else spec.SOURCES
    return {
        "projects": projects,
        "departments": departments,
        "request_types": request_types,
        "custom_fields": custom,
        "sources": {
            name: {
                "groups": sorted(spec.GROUPS[name]),
                "dates": sorted(spec.DATES[name]),
                "measures": sorted(spec.MEASURES[name]),
            }
            for name in names
        },
        "scope": {key: str(value) for key, value in scope.items()},
        "kinds": KINDS,
        "functions": spec.FUNCTIONS,
        "buckets": spec.BUCKETS,
    }


def _filters(name, filters, schema):
    """Allow simple conjunctive filters. A place restriction is always a separate positive condition."""
    choices = {}
    if name in dashboards.PROJECT_SOURCES:
        choices["project_id"] = schema["projects"]
    if name in DEPARTMENT_SOURCES:
        choices["department"] = schema["departments"]
    if name == "requests":
        choices["type"] = schema["request_types"]
    allowed = set(spec.DATES[name]) | set(schema["custom_fields"].get(name, {}))
    if name in spec.ITEM_SOURCES:
        allowed.update(("priority", "state_group" if name == "work_items" else "status"))
    if name == "approval_steps":
        allowed.update(("approval_state", "approval_target_state"))
    leaves = []
    for key, value in filters.items():
        base, _, suffix = key.partition("__")
        if not isinstance(value, str) or not value.strip():
            raise compile.CardProblem("bad_spec")
        if base in choices:
            ids = value.split(",") if suffix == "in" else [value]
            if any(item not in choices[base] for item in ids):
                raise compile.CardProblem("bad_spec")
        elif base not in allowed:
            raise compile.CardProblem("bad_spec")
        leaves.append({key: value})
    for key, value in schema["scope"].items():
        place = {"department" if key == "department_id" else key: value}
        if place not in leaves:
            leaves.insert(0, place)
    if not leaves:
        return {}
    return leaves[0] if len(leaves) == 1 else {"and": leaves}


def checked(kind, body, schema, user_id, locale):
    """Compile but never execute. A silently dropped condition would change the meaning of the draft."""
    if kind not in KINDS:
        raise compile.CardProblem("bad_spec")
    checked = spec.check(kind, body)
    name = checked["source"]
    source = sources.get(name)
    if not source or name not in schema["sources"]:
        raise compile.CardProblem("bad_spec")
    calculation = kinds_more.calculation(kind, checked)
    for field in [*calculation["measures"], calculation["group_by"] or {}]:
        key = field.get("key", "")
        if spec.CUSTOM.fullmatch(key) and key not in schema["custom_fields"].get(name, {}):
            raise compile.CardProblem("field_unavailable")
    compile.compile_plan(kind, calculation, source, user_id, locale, timezone.now())
    checked["filters"] = _filters(name, checked["filters"], schema)
    if checked["filters"]:
        _, ignored = compile.apply_filters(
            scoped.of(name, user_id), source, [checked["filters"]], currency=checked.get("currency")
        )
        if ignored or spec.tree_problem(checked["filters"]):
            raise compile.CardProblem("bad_spec")
    return checked
