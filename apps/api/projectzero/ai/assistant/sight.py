# SPDX-License-Identifier: AGPL-3.0-only

"""The only door through which the assistant reads content, always as the person who asks and as it is at this moment.

Nobody learns here what the screens do not show them. What is closed to the person gives None, like what does not exist.
Emergency access counts for nothing. No private notes, organization overview or audit log is read here.
"""

from datetime import datetime, time, timedelta
from typing import NamedTuple
from uuid import UUID

from django.db.models import Count, F, Q
from django.utils import timezone

from projectzero.ai import dates, states
from projectzero.ai.clean import from_html
from projectzero.core import i18n
from projectzero.core.permissions import ORGANIZATION, PROJECT, PROJECT_ITEMS_WRITE, PROJECT_READ
from projectzero.items import second_names, status_sets
from projectzero.items.personal_models import PersonalTask
from projectzero.org import access
from projectzero.org.models import TeamMember
from projectzero.org.workspace import the_workspace
from projectzero.proj.tpl import sharing
from projectzero.req import approval_rows, queues
from projectzero.req.models import Request, Status, Step
from plane.db.models import Cycle, Issue, IssueComment, Label, Module, ProjectMember, State, StateGroup, Sticky

MOST_TITLES = 500
# The level in Plane from which on a person can have work items.
ASSIGNABLE = 15


class Own(NamedTuple):
    """A sticky or a personal task."""

    id: UUID
    text: str


class Project(NamedTuple):
    id: UUID
    name: str
    # In their order, as `states.match` takes them.
    states: list
    # As `names.match` takes them. The members are those who can have work items.
    labels: list
    members: list
    # How many people can read the project.
    members_count: int


class Item(NamedTuple):
    title: str
    description: str
    # The newest first, without those that have no text.
    comments: list


class Place(NamedTuple):
    name: str
    # The first and the last day, or None.
    period: tuple | None
    # {what is counted: how many}: `total`, each group of `states.GROUPS`, `late`, and for a period `finished`, `added`.
    counts: dict
    # (title, group of its state, whether it is late), the last changed first.
    items: list


# What belongs to the person alone


def stickies(user):
    """In the order of the Stickies page."""
    rows = Sticky.objects.filter(workspace=the_workspace(), owner=user).order_by("-sort_order", "-created_at")
    return [
        Own(id, _joined(name, from_html(html))) for id, name, html in rows.values_list("id", "name", "description_html")
    ]


def personal_tasks(user):
    """Those that are not done, in the order of their page."""
    rows = PersonalTask.objects.of(user.id).filter(done_at=None).order_by("due_on", "created_at")
    return [Own(id, _joined(title, notes)) for id, title, notes in rows.values_list("id", "title", "notes")]


def _joined(*parts):
    return "\n".join(part.strip() for part in parts if part and part.strip())


# Projects


def _projects(user):
    """Those that the person reads through a role. The queue of a department is none of them, and what is open through
    emergency access alone is left out."""
    projects, _ = access.readable(user.id)
    return projects.filter(archived_at=None)


def open_to_add(user):
    """{ID: name} of the projects in which the person may add work items."""
    held = [place[PROJECT] for place in access.places_with(user.id, PROJECT_ITEMS_WRITE)]
    return dict(_projects(user).filter(id__in=held).values_list("id", "name"))


def can_add(user, id):
    return id in open_to_add(user)


def can_add_anywhere(user):
    return bool(open_to_add(user))


def has_task_template(user):
    locale = i18n.locale_of(user)
    return (
        sharing.visible_to(user.id)
        .filter(kind="work_item", for_schedule=False, current_version__isnull=False, hidden_at=None)
        .filter(Q(example_key=None) | Q(example_key__endswith=f":{locale}"))
        .exists()
    )


def holds_anywhere(user, permission):
    """Whether the person holds the permission in at least one place."""
    return bool(access.places_with(user.id, permission))


def held_anywhere(user):
    """Every permission that the person holds in at least one place."""
    held = access.everything(user.id)
    return held.pop(ORGANIZATION).union(*(keys for places in held.values() for keys in places.values()))


def project(user, id):
    found = _projects(user).filter(id=id).first()
    if not found:
        return None
    members = ProjectMember.objects.filter(
        project=found, is_active=True, role__gte=ASSIGNABLE, member__is_active=True, member__is_bot=False
    )
    people = members.values(
        "member_id", "member__display_name", "member__first_name", "member__last_name", "member__email"
    )
    return Project(
        id=found.id,
        name=found.name,
        states=_named("state", State.objects.filter(project=found).order_by("sequence"), "group", "default"),
        labels=_named("label", Label.objects.filter(project=found)),
        members=[
            {
                "id": person["member_id"],
                "display_name": person["member__display_name"],
                "first_name": person["member__first_name"],
                "name": f"{person['member__first_name']} {person['member__last_name']}".strip(),
                "email": person["member__email"],
            }
            for person in people
        ],
        members_count=len(access.holders(PROJECT_READ, {PROJECT: found.id})),
    )


# What a confirmed step of a plan needs to know of a project that the person reads through a role


def is_finished(user, state_id):
    """Whether the state belongs to the finished group."""
    return State.objects.filter(id=state_id, project__in=_projects(user), group=StateGroup.COMPLETED).exists()


def first_finished(user, project_id):
    """The ID of the first state of the finished group of the project, or None."""
    found = State.objects.filter(project_id=project_id, project__in=_projects(user), group=StateGroup.COMPLETED)
    return next(iter(found.order_by("sequence").values_list("id", flat=True)[:1]), None)


def has_cycle(user, project_id, id):
    """Whether the cycle is one of the project's and not archived."""
    cycles = Cycle.objects.filter(id=id, project_id=project_id, project__in=_projects(user), archived_at=None)
    return cycles.exists()


def has_modules(user, project_id, ids):
    """Whether every module is one of the project's and not archived."""
    modules = Module.objects.filter(id__in=ids, project_id=project_id, project__in=_projects(user), archived_at=None)
    return modules.count() == len(ids)


def _named(kind, rows, *columns):
    if kind == "state":
        rows = rows.select_related("pz_status__status")
        things = [
            {"id": row.id, "name": row.name, "group": status_sets.group(row), "default": row.default} for row in rows
        ]
    else:
        things = list(rows.values("id", "name", *columns))
    arabic = second_names.read(kind, [thing["id"] for thing in things])
    return [thing | {"name_ar": arabic.get(thing["id"], "")} for thing in things]


# Work items


def _open_items(user):
    projects = _projects(user)
    return projects, Issue.issue_objects.filter(project__in=projects)


def item(user, id):
    _, items = _open_items(user)
    found = items.filter(id=id).first()
    if not found:
        return None
    comments = IssueComment.objects.filter(issue=found).order_by("-created_at").values_list("comment_html", flat=True)
    return Item(found.name, from_html(found.description_html), [text for text in map(from_html, comments) if text])


def item_ref(user, id):
    """`(ID, code)` of a work item, such as WEB-12, or None when the person cannot open it now."""
    found = Issue.objects.filter(id=id, project__in=_projects(user)).select_related("project").first()
    return found and (found.id, f"{found.project.identifier}-{found.sequence_id}")


def place(user, what, id, period=None):
    """A `cycle`, a `module` or a `project`, and what is counted in it. The first two may have a period of their own."""
    projects, items = _open_items(user)
    if what == "project":
        found = projects.filter(id=id).first()
        items = items.filter(project=id)
    else:
        model, link = {"cycle": (Cycle, "issue_cycle"), "module": (Module, "issue_module")}[what]
        found = model.objects.filter(id=id, project__in=projects).first()
        items = items.filter(**{f"{link}__{what}": id, f"{link}__deleted_at": None})
    if not found:
        return None

    # The person's own day, as in the lists they look at.
    zone, today, closed = dates.zone(user), dates.today(user), status_sets.FINISHED
    period = period or _own_period(what, found, zone)
    counted = {group: status_sets.group_filter([group]) for group in states.GROUPS}
    counted["late"] = Q(target_date__lt=today) & ~Q(state__group__in=closed)
    if period:
        counted |= {"finished": _within("completed_at", period, zone), "added": _within("created_at", period, zone)}
    counts = items.aggregate(total=Count("id"), **{name: Count("id", filter=which) for name, which in counted.items()})
    rows = (
        items.annotate(status=status_sets.group_column())
        .order_by("-updated_at")
        .values_list("name", "status", "target_date")[:MOST_TITLES]
    )
    listed = [(name, group, bool(due and due < today and group not in closed)) for name, group, due in rows]
    return Place(found.name, period, counts, listed)


def _own_period(what, place, zone):
    if what == "cycle" and place.start_date and place.end_date:
        return tuple(timezone.localdate(moment, zone) for moment in (place.start_date, place.end_date))
    if what == "module" and place.start_date and place.target_date:
        return place.start_date, place.target_date
    return None


def _within(column, period, zone):
    first, last = period
    begin, end = (datetime.combine(day, time.min, zone) for day in (first, last + timedelta(days=1)))
    return Q(**{f"{column}__gte": begin, f"{column}__lt": end})


def project_teammates(user_id, place):
    """People who share an actual team with the caller and are assignable in this project."""
    own = TeamMember.objects.filter(user_id=user_id).values("team_id")
    members = [member["id"] for member in place.members]
    return TeamMember.objects.filter(team_id__in=own, user_id__in=members).values_list("user_id", flat=True).distinct()


def filter_fields(user, place):
    """The names may go to the model. Options, types and IDs stay here for reading its answer."""
    from projectzero.items import field_access, fields, query

    if not place:
        return []
    result = []
    for field in field_access.visible_fields(user.id, {PROJECT: place.id}).values():
        kind = fields.stored_type(field.type, field.config)
        if kind not in query.LOOKUPS:
            continue
        options = [
            {"id": option.id, "name": option.name_en, "name_ar": option.name_ar} for option in field.options.all()
        ]
        result.append(((field.name_en, field.name_ar), (f"customproperty_{field.id}", kind, options)))
    return result


def check_filter(user, place, tree):
    """Validate against the list engine without running a search. A dropped condition changes the question."""
    from projectzero.items import query

    if place and not _projects(user).filter(pk=place.id).exists():
        return False
    return not query.check(tree, user.id, place and place.id)


def _pending(user):
    """The Approvals tab, restricted to active steps the caller can actually decide."""
    return (
        approval_rows.waiting(user.id)
        .filter(
            step__state=Step.State.ACTIVE,
            step__request_id=F("request_id"),
            step__cycle=F("request__cycle"),
            request__status__standard=Status.Standard.WAITING_FOR_APPROVAL,
            request__submitted_at__isnull=False,
        )
        .exclude(Q(request__requester_id=user.id) | Q(request__submitted_by_id=user.id))
        .select_related("request__issue__project")
    )


def has_approvals(user):
    return _pending(user).exists()


def _snapshot(assignment):
    request = assignment.request
    return {
        "assignment_id": str(assignment.pk),
        "step_id": str(assignment.step_id),
        "cycle": request.cycle,
        "type_version_id": str(request.type_version_id),
        "assignment_updated": assignment.updated_at.isoformat(),
        "step_updated": assignment.step.updated_at.isoformat(),
        "request_updated": request.updated_at.isoformat(),
        "issue_updated": request.issue.updated_at.isoformat(),
    }


def pending_approvals(user, limit, refs=None):
    pending = _pending(user)
    if refs:
        # Search the entire queue for these exact pairs, including those beyond the first page.
        selected = Q()
        for ref in refs:
            code, sequence = ref.split("-")
            selected |= Q(request__issue__project__identifier=code, request__issue__sequence_id=int(sequence))
        pending = pending.filter(selected)
    slug, locale = the_workspace().slug, i18n.locale_of(user)
    rows = []
    for entry in pending[:limit]:
        issue, step = entry.request.issue, entry.step
        ref = queues.number(issue)
        shown = {
            "id": str(entry.request_id),
            "ref": ref,
            "title": issue.name,
            "step": i18n.label(step.name_en, step.name_ar, locale),
            "link": f"/{slug}/browse/{ref}/",
        }
        rows.append((shown, _snapshot(entry)))
    return rows


def lock_approval(user, action):
    """Lock in the same order as decide(). The caller's transaction holds the locks through the normal POST."""
    thing, before = action["thing"], action["before"]
    requests = Request.objects.visible_to(user.id).select_for_update(of=("self",))
    if not requests.filter(pk=thing["id"]).first():
        return False
    assignment = (
        _pending(user)
        .filter(pk=before["assignment_id"], request_id=thing["id"])
        .select_for_update(of=("self", "step", "request__issue"))
        .first()
    )
    return bool(
        assignment
        and _snapshot(assignment) == before
        and queues.number(assignment.request.issue) == thing["ref"]
        and assignment.request.issue.name == thing["title"]
    )


def approved_ref(user, request_id):
    """Replay links require a still-visible request and the caller’s own decision."""
    decided = approval_rows.decided(user.id).filter(request_id=request_id).values("request_id")
    request = Request.objects.visible_to(user.id).filter(pk__in=decided).select_related("issue__project").first()
    return request and queues.number(request.issue)


def allows_work_references(user, codes):
    """The assistant can only use references in projects it can already read, never a queue namespace."""
    return set(codes) <= set(_projects(user).filter(identifier__in=codes).values_list("identifier", flat=True))


def request_types(user):
    """Only the names of the request types this caller can submit."""
    from projectzero.req import portal

    locale = i18n.locale_of(user)
    return [
        (type_id, i18n.name(en, ar, locale))
        for type_id, en, ar in portal.open_to(user.id).values_list("id", "item_type__name_en", "item_type__name_ar")
    ]


def has_request_types(user):
    from projectzero.req import portal

    return portal.open_to(user.id).exists()


def request_type(user, type_id, *, lock=False):
    """The same form and disclosure as the caller sees in the request catalogue."""
    import json

    from crum import impersonate
    from django.core.serializers.json import DjangoJSONEncoder

    from projectzero.req import portal, types

    types_in_sight = portal.open_to(user.id)
    if lock:
        types_in_sight = types_in_sight.select_for_update(of=("self",))
    if not (found := types_in_sight.filter(pk=type_id).first()):
        return None
    with impersonate(user):
        described = json.loads(json.dumps(portal.describe(found, user.id), cls=DjangoJSONEncoder))
    shown = {q["field_id"]: q for section in described["form"]["sections"] for q in section["questions"]}
    questions = [q | shown[q["field_id"]] for q in types.questions_of(found.current_version.definition)]
    return described, questions


def questions_asked(described, answers):
    """Those that the form asks after these answers."""
    from projectzero.req import conditions

    return conditions.asked(described["form"], answers)[0]


def clean_request_answer(question, raw):
    """Use the same field conversion and validation as a normal request form answer."""
    from projectzero.items import fields, values

    kind = question["type"]
    option_ids = [opt["id"] for opt in question["options"]]
    config = question.get("config") or {}
    try:
        checked = fields.clean(kind, raw, option_ids, config)
    except fields.Bad as error:
        return None, error.code
    if checked is None:
        return None, None
    if kind in fields.MULTI:
        return [values.as_json(kind, item, config) for item in checked], None
    return values.as_json(kind, checked, config), None


def _own_requests(user):
    return Request.objects.visible_to(user.id).filter(Q(requester=user) | Q(submitted_by=user))


def lock_request_draft(user, draft, type_id):
    """The submitted draft must still be the proposal this person reviewed, untouched in the normal editor."""
    found = (
        _own_requests(user)
        .filter(pk=draft, type_id=type_id, status__standard=Status.Standard.DRAFT, submitted_at=None)
        .select_related("issue")
        .select_for_update(of=("self", "issue"))
        .first()
    )
    # The underlying item is created before the request. Each normal edit bumps its updated_at, including answer edits.
    return bool(found and found.issue.updated_at <= found.created_at)


def request_ref(user, request_id):
    """Recovery only discloses the number of a still-accessible draft or request belonging to this person."""
    found = _own_requests(user).filter(pk=request_id).select_related("issue__project").first()
    return found and queues.number(found.issue)


def work_targets(user, *, ids=None, codes=None, project_id=None, title=None, assigned=False, lock=False):
    """The same visible rows as for summaries, without descriptions or comments."""
    from projectzero.ai.assistant.refs import Target

    _, rows = _open_items(user)
    limit = 50
    if codes:
        selected = Q()
        for ref in codes:
            code, sequence = ref.split("-")
            if len(sequence) <= 10:
                selected |= Q(project__identifier=code, sequence_id=int(sequence))
        if not selected:
            return []
        rows = rows.filter(selected)
    elif ids is not None:
        rows = rows.filter(pk__in=ids)
    elif project_id and title:
        rows = rows.filter(project_id=project_id, name__icontains=title).order_by("name", "pk")
        limit = 8
    elif assigned:
        rows = (
            rows.filter(issue_assignee__assignee=user, issue_assignee__deleted_at=None)
            .exclude(state__group__in=status_sets.FINISHED)
            .order_by("target_date", "pk")
        )
        limit = 20
    else:
        return []
    if lock:
        rows = rows.select_for_update(of=("self",))
    rows = rows.select_related("project", "state").prefetch_related(
        "issue_assignee", "label_issue", "issue_module", "issue_cycle"
    )
    found = []
    for item in rows[:limit]:
        values = {
            "title": item.name,
            "state_id": str(item.state_id) if item.state_id else None,
            "priority": item.priority,
            "start_date": item.start_date and item.start_date.isoformat(),
            "target_date": item.target_date and item.target_date.isoformat(),
            "assignee_ids": sorted(str(v.assignee_id) for v in item.issue_assignee.all()),
            "label_ids": sorted(str(v.label_id) for v in item.label_issue.all()),
            "module_ids": sorted(str(v.module_id) for v in item.issue_module.all()),
            "cycle_id": next((str(v.cycle_id) for v in item.issue_cycle.all()), None),
            "parent": str(item.parent_id) if item.parent_id else None,
        }
        found.append(
            Target(
                item.id,
                "item",
                item.name,
                f"{item.project.identifier}-{item.sequence_id}",
                item.project_id,
                values,
                item.state.name if item.state else "",
            )
        )
    return found


def private_targets(user, *, ids=None, title=None, lock=False):
    from projectzero.ai.assistant.refs import Target, move_revision

    rows = PersonalTask.objects.of(user.id)
    if ids is not None:
        rows = rows.filter(pk__in=ids)
    else:
        rows = rows.filter(done_at=None).order_by("due_on", "created_at")
    if title:
        rows = rows.filter(title__icontains=title)
    if lock:
        rows = rows.select_for_update()
    return [
        Target(
            task.id,
            "personal",
            task.title,
            None,
            None,
            {
                "title": task.title,
                "priority": task.priority,
                "done": bool(task.done_at),
                "due_on": task.due_on and task.due_on.isoformat(),
            },
            revision=move_revision(task),
        )
        for task in rows[:50]
    ]


def named_placement(user, project_id, key, word):
    from projectzero.ai import names
    from projectzero.ai.spelling import same_spelling

    model = Cycle if key == "cycle" else Module
    rows = model.objects.filter(project_id=project_id, project__in=_projects(user), archived_at=None)
    if key == "cycle" and same_spelling(word) in ("current", "الحالي", "الحاليه"):
        now = timezone.now()
        ids = list(rows.filter(start_date__lte=now, end_date__gte=now).values_list("id", flat=True)[:2])
        if len(ids) == 1:
            return ids[0], None
        return None, "several_found" if ids else "nobody_found"
    return names.match(word, rows.values("id", "name"))


def parent_allowed(user, project_id, parent_id, child=None):
    """Neither a different project nor the item's descendants are valid parents."""
    _, rows = _open_items(user)
    seen = {str(child)}
    while parent_id:
        if str(parent_id) in seen:
            return False
        seen.add(str(parent_id))
        item = rows.filter(pk=parent_id, project_id=project_id).values("parent_id").first()
        if not item:
            return False
        parent_id = item["parent_id"]
    return True
