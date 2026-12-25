# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Parts of a project template that have to be matched or made afresh in the new project."""

import re
from copy import deepcopy
from uuid import UUID

from projectzero.core import i18n
from projectzero.core.permissions import PROJECT
from projectzero.items import definitions, fields, status_sets
from projectzero.items.field_models import FieldRole, ItemType
from projectzero.items.status_models import ProjectStatusSet
from plane.db.models import IssueType


AN_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)


def destination_set(source, department_id):
    """Resolve the portable name only within the destination. A department takes precedence over the organization."""
    name = ((source.get("status_set") or {}).get("name") or "").strip().casefold()
    offered = list(status_sets._offered(department_id).order_by("pk"))
    if name:
        for row in sorted(offered, key=lambda one: one.department_id is None):
            if name in (row.name_en.strip().casefold(), row.name_ar.strip().casefold()):
                return row
    if not offered and source.get("states"):
        # An imported installation can have only project-local statuses.
        return None
    return status_sets.standard(department_id)


def state_rows(collection):
    return [
        {
            "name": one.name_en or one.name_ar,
            "name_ar": one.name_ar,
            "group": one.group,
            "default": one.is_default,
            "color": one.color,
        }
        for one in collection.statuses.all()
    ]


def state_request(source, wanted):
    """Older templates specify a state's name alone. Its original group is the fallback in another status set."""
    if not wanted or wanted.get("group") or not wanted.get("name"):
        return wanted
    name = wanted["name"].strip().casefold()
    for state in source.get("states", []):
        if name in (state["name"].strip().casefold(), (state.get("name_ar") or "").strip().casefold()):
            return wanted | {"group": state["group"]}
    return wanted


def _texts(row, prefix="name"):
    return {lang: getattr(row, f"{prefix}_{lang}") for lang in ("en", "ar")}


def capture(project, visible):
    """Never carry role lists, restricted definitions, calculated values, or a default referring to a person."""
    current = ProjectStatusSet.objects.filter(project=project).select_related("set").first()
    types = (
        ItemType.objects.filter(
            project=project, category=ItemType.Category.TASK, issue_type__deleted_at=None, issue_type__is_active=True
        )
        .select_related("issue_type")
        .order_by("issue_type__level", "id")
    )
    own = [row for row in visible.values() if row.project_id == project.id and row.type not in fields.COMPUTED]
    restricted = set(FieldRole.objects.filter(field__in=own).values_list("field_id", flat=True))
    copied = []
    for row in own:
        if row.id in restricted:
            continue
        spec = {
            "id": str(row.id),
            "name": _texts(row),
            "help": _texts(row, "help"),
            "type": row.type,
            "required": row.required,
            "options": [
                {"id": str(option.id), "label": _texts(option), "color": option.color}
                for option in row.options.all()
                if not option.archived
            ],
        }
        if row.type == "money":
            spec["config"] = {"currency": row.config.get("currency", "")}
        if row.type not in ("person", "people", "department", "file", "files", "relation") and row.default is not None:
            spec["default"] = row.default
        copied.append(spec)
    return {
        "types": [
            {"name": _texts(row), "is_milestone": row.is_milestone, "color": fields.color_of(row)} for row in types
        ],
        "fields": copied,
        "status_set": {"name": current.set.name_en or current.set.name_ar} if current else None,
        "dashboards": [],
    }


def valid_definitions(source):
    """Use the field writer's input schema. A payload cannot choose role grants or IDs in the new project."""
    from projectzero.items.views.fields import NewField

    seen = {"task", "مهمة", *(i18n.t("meetings.type", locale).casefold() for locale in i18n.LOCALES)}
    types, specs = source.get("types", []), source.get("fields", [])
    if not isinstance(types, list) or not isinstance(specs, list):
        return False
    for item in types:
        if not isinstance(item, dict) or not isinstance(item.get("name"), dict):
            return False
        pair = [item["name"].get(lang, "") for lang in ("en", "ar")]
        if any(not isinstance(name, str) or len(name) > 255 for name in pair):
            return False
        names = {name.strip().casefold() for name in pair if name.strip()}
        if not names or seen & names or not isinstance(item.get("is_milestone", False), bool):
            return False
        if not fields.TYPE_COLOR.fullmatch(str(item.get("color", ""))):
            return False
        seen.update(names)
    ids = set()
    for spec in specs:
        if not isinstance(spec, dict) or not NewField(data=spec).is_valid():
            return False
        kind = spec["type"]
        if kind not in fields.ALL_TYPES or kind in fields.COMPUTED or spec.get("view_roles") or spec.get("edit_roles"):
            return False
        if kind in ("person", "people", "department", "relation", "file", "files") and spec.get("default") is not None:
            return False
        if not isinstance(spec.get("required", False), bool):
            return False
        options = spec.get("options", [])
        if len(options) > definitions.MOST_OPTIONS or (options and kind not in definitions.WITH_OPTIONS):
            return False
        for name in [spec["name"], *(option["label"] for option in options)]:
            if any(
                not isinstance(name[lang], str) or len(name[lang]) > definitions.LONGEST_NAME for lang in ("en", "ar")
            ):
                return False
            if not (name["en"].strip() or name["ar"].strip()):
                return False
        for entry in [spec, *spec.get("options", [])]:
            key = entry.get("id")
            try:
                if not isinstance(key, str) or str(UUID(key)) != key or key in ids:
                    return False
            except ValueError:
                return False
            ids.add(key)
    return True


def _choices(value, mapping):
    if isinstance(value, list):
        return [_choices(one, mapping) for one in value]
    return mapping.get(value, value) if isinstance(value, str) else value


def _mapped_view(value, mapping):
    """Display and filter keys can name project fields even in nested filter expressions."""
    if isinstance(value, str):
        return AN_ID.sub(lambda match: mapping.get(match[0].lower(), match[0]), value)
    if isinstance(value, list):
        return [_mapped_view(item, mapping) for item in value]
    if isinstance(value, dict):
        return {_mapped_view(k, mapping): _mapped_view(v, mapping) for k, v in value.items()}
    return value


def install(actor, project, payload):
    """Use new IDs for every row, including options referenced by defaults, work items and saved views."""
    from projectzero.items.views.fields import NewField

    content = deepcopy(payload)
    source = content["project"]
    for level, item in enumerate(source.get("types", [])):
        en, ar = (item["name"].get(lang, "").strip() for lang in ("en", "ar"))
        kind = IssueType.objects.create(
            workspace_id=project.workspace_id,
            name=en or ar,
            logo_props=fields.type_logo(item.get("color")),
            level=level,
        )
        ItemType.objects.create(
            project=project,
            category=ItemType.Category.TASK,
            issue_type=kind,
            name_en=en,
            name_ar=ar,
            is_milestone=item.get("is_milestone", False),
        )
    mapping, options = {}, {}
    for spec in source.get("fields", []):
        body = NewField(data=spec)
        body.is_valid(raise_exception=True)
        given = dict(body.validated_data)
        default = given.pop("default", None)
        previous = [str(option.pop("id")) for option in given.get("options", [])]
        field = definitions.create(actor, {PROJECT: project.id}, given)
        mapping[spec["id"]] = str(field.id)
        own = dict(zip(previous, (str(o.pk) for o in field.options.order_by("position")), strict=True))
        options[spec["id"]] = own
        mapping.update(own)
        if default is not None:
            definitions.update(actor, field, {"default": _choices(default, own)})
    for item in content.get("items", []):
        if not item.get("fields"):
            continue
        mapped = {}
        for key, entry in item["fields"].items():
            if key in options:
                if isinstance(entry, dict) and "value" in entry:
                    entry["value"] = _choices(entry["value"], options[key])
                else:
                    entry = _choices(entry, options[key])
            mapped[mapping.get(key, key)] = entry
        item["fields"] = mapped
    if mapping:
        for view in source.get("views", []):
            for part in ("filters", "display_filters", "display_properties", "rich_filters"):
                if part in view:
                    view[part] = _mapped_view(view[part], mapping)
    return content
