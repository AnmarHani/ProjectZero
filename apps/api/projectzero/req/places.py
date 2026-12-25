# SPDX-License-Identifier: AGPL-3.0-only

"""What the tree of places (`projectzero.org.tree`) shows of request types and requests."""

from django.db.models import Count, Q

from projectzero.core import hooks, i18n
from projectzero.core.permissions import DEPARTMENT, DEPT_REQUESTS_READ_ALL, DEPT_TYPES_MANAGE, TYPE_REQUESTS_READ
from projectzero.org import access, placement
from projectzero.org.tree import Row
from projectzero.req.models import Request, RequestType
from projectzero.req.resolve_rows import types_of
from projectzero.req.service import lifecycle

State = RequestType.State

placement.register("type", RequestType, ~Q(state=State.RETIRED))


def in_tree(user_id):
    """(the types that the person resolves or builds, {department: how many requests there wait for work}).

    Who resolves, reads or manages requests of a department has a number there, and nobody else. It counts requests of
    those types only, so not what they asked for themselves or were asked to approve.
    """
    resolved = Q(id__in=types_of(user_id)) & ~Q(state=State.DRAFT)
    built = Q(id__in=access.types_with(user_id, DEPT_TYPES_MANAGE))
    shown = (
        RequestType.objects.filter(resolved | built)
        .exclude(state=State.RETIRED)
        .select_related("item_type__issue_type")
        .defer("draft")
    )

    reads_all = access.types_with(user_id, DEPT_REQUESTS_READ_ALL)
    viewed = Q(id__in=access.types_with(user_id, TYPE_REQUESTS_READ)) & ~Q(state=State.DRAFT)
    readable = RequestType.objects.filter(resolved | viewed | Q(id__in=reads_all))
    waiting = Request.objects.visible_to(user_id).filter(type__in=readable, status__standard__in=lifecycle.IN_WORK)
    departments = [*_reads_all_there(user_id), *readable.values_list("department", flat=True)]
    counts = dict.fromkeys(departments, 0) | dict(waiting.values_list("department").annotate(Count("pk")))
    locale = i18n.current_locale()
    return [_row(type, locale) for type in shown], counts


hooks.register("types_in_tree", in_tree)


def _reads_all_there(user_id):
    """The departments where the person reads the requests of every type, also while there is none yet."""
    held = access.held(user_id).items()
    return [id for (kind, id), there in held if kind == DEPARTMENT and DEPT_REQUESTS_READ_ALL in there.flowing]


def _in_places():
    """(ID, department, folder) of every type, in any state: a role may be given on a draft."""
    return RequestType.objects.values_list("id", "department_id", "folder_id")


def _names(ids, locale):
    found = RequestType.objects.filter(id__in=ids).values_list("id", "item_type__name_en", "item_type__name_ar")
    return {id: i18n.label(name_en, name_ar, locale) for id, name_en, name_ar in found}


def _row(type, locale):
    item_type = type.item_type
    return Row(
        "type",
        type.id,
        i18n.label(item_type.name_en, item_type.name_ar, locale),
        type.department_id,
        type.folder_id,
        (type.sort_order, type.created_at),
        {"category": item_type.category, "logo_props": item_type.issue_type.logo_props},
    )


hooks.register("types_in_places", _in_places)
hooks.register("type_names", _names)
