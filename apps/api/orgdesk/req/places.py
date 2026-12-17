# SPDX-License-Identifier: AGPL-3.0-only

"""What the tree of places (`orgdesk.org.tree`) shows of request types and requests."""

from django.db.models import Count, Q

from orgdesk.core import hooks, i18n
from orgdesk.core.permissions import DEPARTMENT, DEPT_REQUESTS_READ_ALL, DEPT_TYPES_MANAGE
from orgdesk.org import access, audience, placement
from orgdesk.org.tree import Row
from orgdesk.req.models import Request, RequestType
from orgdesk.req.resolve_rows import types_of
from orgdesk.req.service import lifecycle

State = RequestType.State

placement.register("type", RequestType, ~Q(state=State.RETIRED))


def in_tree(user_id):
    """(the types that the person resolves or builds, {department: how many requests there wait for work}).

    Who resolves, reads or manages requests of a department has a number there, and nobody else. It counts requests of
    those types only, so not what they asked for themselves or were asked to approve.
    """
    resolved = Q(id__in=types_of(user_id)) & ~Q(state=State.DRAFT)
    built = Q(department__in=_where(user_id, DEPT_TYPES_MANAGE))
    shown = (
        RequestType.objects.filter(resolved | built)
        .exclude(state=State.RETIRED)
        .select_related("item_type__issue_type")
        .defer("draft")
    )

    reads_all = _where(user_id, DEPT_REQUESTS_READ_ALL)
    viewed = Q(viewer_audience__in=audience.audiences_of(user_id)) & ~Q(state=State.DRAFT)
    readable = RequestType.objects.filter(resolved | viewed | Q(department__in=reads_all))
    waiting = Request.objects.visible_to(user_id).filter(type__in=readable, status__standard__in=lifecycle.IN_WORK)
    departments = [*reads_all, *readable.values_list("department", flat=True)]
    counts = dict.fromkeys(departments, 0) | dict(waiting.values_list("department").annotate(Count("pk")))
    locale = i18n.current_locale()
    return [_row(type, locale) for type in shown], counts


hooks.register("types_in_tree", in_tree)


def _where(user_id, permission):
    return [place[DEPARTMENT] for place in access.places_with(user_id, permission)]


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
