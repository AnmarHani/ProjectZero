# SPDX-License-Identifier: AGPL-3.0-only

"""Which fields there are in a place, and who may know of them, change their values and define them.

Whoever reads values asks here first and passes the fields to `values.read`. A field that is missing from
`visible_fields` is treated like one that never existed: no value, no name, no count and no error of its own.
"""

from django.db.models import Prefetch, Q

from projectzero.core.permissions import (
    DEPARTMENT,
    DEPT_REQUESTS_READ_ALL,
    DEPT_REQUESTS_RESOLVE,
    DEPT_TYPES_MANAGE,
    ORG_SETTINGS_MANAGE,
    ORGANIZATION,
    PROJECT,
    PROJECT_FIELDS_MANAGE,
    PROJECT_ITEMS_WRITE,
    PROJECT_READ,
    TYPE,
)
from projectzero.items.field_models import Field, FieldOption, FormulaDep
from projectzero.items.fields import COMPUTED
from projectzero.org import access
from projectzero.org.access import compare, machines, places

MANAGE = {ORGANIZATION: ORG_SETTINGS_MANAGE, DEPARTMENT: DEPT_TYPES_MANAGE, PROJECT: PROJECT_FIELDS_MANAGE}
# Belonging to a department is not enough: the name of a field can tell what people ask for.
WORKS_ON_REQUESTS = (DEPT_TYPES_MANAGE, DEPT_REQUESTS_READ_ALL, DEPT_REQUESTS_RESOLVE)


def may_manage(user_id, place):
    [place_type] = place
    return place_type in MANAGE and access.can(user_id, MANAGE[place_type], place)


def may_list(user_id, place):
    """Whether the person may ask which fields there are in this place. Those of the organization are part of every
    other place."""
    if ORGANIZATION in place:
        somewhere = (ORG_SETTINGS_MANAGE, PROJECT_READ, *WORKS_ON_REQUESTS)
        return any(access.places_with(user_id, permission) for permission in somewhere)
    if PROJECT in place:
        return access.can(user_id, PROJECT_READ, place)
    if DEPARTMENT not in place:  # a folder or a type has no fields of its own
        return False
    # Of the requests of a department one works on some types, and the department itself holds none.
    return access.anywhere_in(user_id, WORKS_ON_REQUESTS, place)


def fields_at(place):
    """Those that apply there, without the hidden ones. Not yet what a person may see of them."""
    return list(_applying(place).filter(hidden_at=None))


def visible_fields(user_id, place):
    """`{field ID: Field}`: those of `fields_at` that the person may know of.

    Whether the person may open a project is asked by the caller, because emergency access opens one item without any
    role in its project.
    """
    return _seen_by(user_id, fields_at(place))


def unrestricted_fields(place):
    """For a single emergency read, no role can reveal a limited field or a calculation using it."""
    return _without_hidden_inputs({str(field.id): field for field in fields_at(place) if not limits_seeing(field)})


def visible_everywhere(user_id):
    """The same over every project the person may read and every department whose requests they work on."""
    projects = access.places_with(user_id, PROJECT_READ)
    on_requests = [place for permission in WORKS_ON_REQUESTS for place in access.places_with(user_id, permission)]
    # Request types are in departments, and so are the fields of their requests.
    departments = [spot for place in on_requests for spot in places.chain(place) if DEPARTMENT in spot]
    found = [*projects, *on_requests, *departments]
    return _seen_by(user_id, _applying(*found).filter(hidden_at=None)) if found else {}


def editable_ids(user_id, place, *, visible=None):
    """The IDs of the fields whose values the person may change on the items of a project."""
    if not access.can(user_id, PROJECT_ITEMS_WRITE, place):
        return set()
    if visible is None:
        visible = visible_fields(user_id, place)
    return {id for id, field in visible.items() if field.type not in COMPUTED and _is_open(user_id, field, "can_edit")}


def manageable(user_id, place):
    """What somebody who manages the fields of the place sees: also those that are limited to others, and the hidden
    ones that they may restore."""
    rows = _applying(place)
    if not may_manage(user_id, {ORGANIZATION: True}):
        rows = rows.exclude(scope_type=ORGANIZATION, hidden_at__isnull=False)
    return list(rows)


def with_details(rows):
    """With everything that says what a field is, in three queries."""
    options = FieldOption.objects.order_by("archived", "position", "created_at")
    return rows.select_related("item_type", "formula").prefetch_related(Prefetch("options", options), "roles")


def _applying(*where):
    projects, departments = ([place[kind] for place in where if kind in place] for kind in (PROJECT, DEPARTMENT))
    where = Q(scope_type=ORGANIZATION) | Q(project__in=projects) | Q(department__in=departments)
    where |= Q(item_type__department__in=departments)
    return with_details(Field.objects.filter(where)).order_by("created_at", "id")


def _seen_by(user_id, rows):
    seen = {str(field.id): field for field in rows if _may_see(user_id, field)}
    return _without_hidden_inputs(seen)


def _without_hidden_inputs(seen):
    """A formula shows what it read, so it is seen only by those who may see every field it reads."""
    formulas = [id for id, field in seen.items() if field.type in COMPUTED]
    if not formulas:
        return seen
    reads = FormulaDep.objects.filter(formula_field__in=formulas, dep_field__isnull=False)
    pairs = [(str(formula), str(read)) for formula, read in reads.values_list("formula_field_id", "dep_field_id")]
    while hidden := {formula for formula, read in pairs if formula in seen and read not in seen}:
        seen = {id: field for id, field in seen.items() if id not in hidden}
    return seen


def _may_see(user_id, field):
    if field.scope_type == Field.Scope.TYPE:
        # The field has the name that the question has in the draft, which nobody else may read yet.
        return may_manage(user_id, field.place)
    if DEPARTMENT in field.place and not may_list(user_id, field.place):
        return False
    return _is_open(user_id, field, "can_view")


def _is_open(user_id, field, limit):
    """Whether nobody is kept from seeing (`can_view`) or changing (`can_edit`) its values, or the person has one of
    the roles that may. A role counts only where the field belongs, with what reaches it from above; for a field of a
    department also on its request types, where its requests are. Who may change may also see."""
    rows = field.roles.all()
    if not any(getattr(row, limit) for row in rows):
        return True
    may = {row.role_id for row in rows if getattr(row, limit) or row.can_edit}
    return bool(may & access.roles_within(user_id, field.place, (TYPE,)))


def may_see_values(user_id, field):
    """Whether the person may see what the field holds on an item that they may read, also while the field is hidden.
    The files of a field follow this (`field_files`)."""
    return _may_see(user_id, field)


def limits_seeing(field):
    """Whether some people are kept from seeing its values."""
    return any(row.can_view for row in field.roles.all())


@compare.register("field")
def _compared(user_id):
    """Only fields that are limited to some roles. Whoever may open an item sees the others."""
    limited = with_details(Field.objects.filter(roles__can_view=True).distinct())
    return [(field.id, None) for field in limited if _is_open(user_id, field, "can_view")]


def open_to(field):
    """The IDs of the roles that may see the values of a field, and of those that may change them. Whoever may change
    may also see. None for everybody."""
    rows = field.roles.all()
    return [
        {row.role_id for row in rows if getattr(row, limit) or row.can_edit}
        if any(getattr(row, limit) for row in rows)
        else None
        for limit in ("can_view", "can_edit")
    ]


@machines.register_role_limits
def _limits():
    fields = Field.objects.filter(Q(roles__can_view=True) | Q(roles__can_edit=True)).distinct()
    for field in fields.prefetch_related("roles"):
        for roles in open_to(field):
            if roles is not None:
                yield places.key(field.place), roles
