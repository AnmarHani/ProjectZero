# SPDX-License-Identifier: AGPL-3.0-only

"""Scoped queryset and published-field visibility for dashboard cards over requests.

A draft request is in no total, for anyone, its author included. Custom fields on requests expose only:
- organization and department fields visible in departments where the viewer holds `dept.requests.read_all` or
  `dept.requests.resolve`;
- published questions of request types where the viewer holds one of those permissions, with labels and options read
  from the type's current published version rather than its draft.
"""

from dataclasses import dataclass
from uuid import UUID

from projectzero.core.permissions import DEPARTMENT, DEPT_REQUESTS_READ_ALL, DEPT_REQUESTS_RESOLVE
from projectzero.items import field_access
from projectzero.items.field_models import Field
from projectzero.org import access
from projectzero.req import types
from projectzero.req.models import Request, RequestType


@dataclass(frozen=True)
class _PublishedOption:
    id: UUID
    name_en: str
    name_ar: str
    color: str


class _PublishedOptions:
    def __init__(self, options):
        self._options = list(options)

    def all(self):
        return self._options


@dataclass(frozen=True)
class _PublishedField:
    id: UUID
    type: str
    config: dict
    name_en: str
    name_ar: str
    options: _PublishedOptions


def requests(user_id, *, include_emergency=True):
    """All submitted requests visible to `user_id`."""
    rows = Request.objects.visible_to(user_id, include_emergency=include_emergency)
    return rows.filter(submitted_at__isnull=False)


def visible_fields(user_id):
    """`{field_id: Field | _PublishedField}` available to `user_id` in request cards and filters."""
    worked_types = access.types_with(user_id, DEPT_REQUESTS_READ_ALL) | access.types_with(
        user_id, DEPT_REQUESTS_RESOLVE
    )
    held_depts = {
        dept_id
        for (kind, dept_id), there in access.held(user_id).items()
        if kind == DEPARTMENT and (DEPT_REQUESTS_READ_ALL in there.flowing or DEPT_REQUESTS_RESOLVE in there.flowing)
    }
    if not worked_types and not held_depts:
        return {}

    request_types = list(RequestType.objects.filter(id__in=worked_types).select_related("current_version"))
    departments = held_depts | {req_type.department_id for req_type in request_types}
    if not departments:
        return {}

    published = _published_questions(request_types)
    result = {}
    raw_by_id = {}
    for dept_id in departments:
        for field_id, field in field_access.visible_fields(user_id, {DEPARTMENT: dept_id}).items():
            if field.scope_type != Field.Scope.TYPE:
                result[field_id] = field
        if published:
            for field in field_access.fields_at({DEPARTMENT: dept_id}):
                if field.scope_type == Field.Scope.TYPE and str(field.id) in published:
                    raw_by_id[str(field.id)] = field

    for field_id, question in published.items():
        field = raw_by_id.get(field_id)
        if field is None:
            continue
        colors = {str(opt.id): opt.color for opt in field.options.all()}
        options = [
            _PublishedOption(
                id=UUID(opt["id"]),
                name_en=opt["label"]["en"],
                name_ar=opt["label"]["ar"],
                color=colors.get(opt["id"], ""),
            )
            for opt in question.get("options") or ()
            if opt.get("id")
        ]
        result[field_id] = _PublishedField(
            id=field.id,
            type=field.type,
            config=field.config,
            name_en=question["label"]["en"],
            name_ar=question["label"]["ar"],
            options=_PublishedOptions(options),
        )
    return result


def _published_questions(request_types):
    questions = {}
    for req_type in request_types:
        if req_type.current_version is None:
            continue
        for question in types.questions_of(req_type.current_version.definition):
            if question.get("field_id"):
                questions[question["field_id"]] = question
    return questions
