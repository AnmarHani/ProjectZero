# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Dashboard fixtures called by the disposable synthetic load seed."""

from dataclasses import dataclass
from datetime import timedelta

from django.db import connection, transaction
from django.utils import timezone

from projectzero.core.permissions import DEPARTMENT, ORGANIZATION, PROJECT
from projectzero.ins import dashboards, spec
from projectzero.ins.dashboard_models import Card, Dashboard
from projectzero.items import fields as item_fields
from projectzero.items import formulas, load_seed
from projectzero.items.field_models import Field
from projectzero.items.formula import Env, check, evaluate
from projectzero.items.formula.check import Checked
from projectzero.org import audience, changes, departments, grants, roles
from projectzero.org.models import Audience, Department, Grant
from projectzero.req import queues, types
from projectzero.req.models import Request, RequestType, Status, TypeVersion
from plane.db.models import Issue, IssueSequence, Workspace

NAME = "Synthetic load dashboard"
DEPARTMENT_PREFIX = "Synthetic load department "
DEPARTMENT_CODES = ("QLDA", "QLDB", "QLDC", "QLDD", "QLDE")
ROLES = ("member", "manager", "department")


@dataclass(frozen=True)
class SeedFormula:
    field: Field
    input_id: str
    checked: Checked

    def evaluate(self, value):
        result = evaluate(
            self.checked.tree, self.checked.type, Env(fields={self.input_id: value}, today=timezone.now().date())
        )
        if not result.ok:
            raise load_seed.Refused(f"The synthetic formula could not be evaluated ({result.error}).")
        return result.value


def make_formula(fields, help_text):
    hours = next(field for field in fields if field.type == "number")
    source = f"{{{hours.name_en}}} * 2"
    checked = check(source, formulas.table(fields))
    if not checked.ok:
        raise load_seed.Refused("Could not compile the synthetic formula.")
    field = Field.objects.create(
        scope_type=ORGANIZATION,
        type="formula",
        name_en="Load calculated hours",
        name_ar="ساعات الحمل المحسوبة",
        help_en=help_text,
        config={"source": source, "result_type": str(checked.type)},
    )
    formulas.save(field, checked)
    return SeedFormula(field, str(hours.id), checked)


def _people(ids):
    return [{"kind": "person", "id": person_id} for person_id in ids]


def make(result, fields, workspace, out):
    viewers = result.people[-len(ROLES) :]
    member, manager, department_manager = viewers
    background = result.people[: -len(ROLES)]
    with transaction.atomic(), changes.change(workspace.owner, NAME) as ch:
        places = [departments.create(ch, code=code, name_en=DEPARTMENT_PREFIX + code) for code in DEPARTMENT_CODES]
        for viewer, role, projects in (
            (member, "editor", result.projects[:2]),
            (manager, "manager", result.projects[:10]),
            (department_manager, "reader", result.projects[5:10]),
        ):
            recipients = audience.make(_people([viewer.pk]))
            for project in projects:
                grants.give(ch, roles.builtin(role), recipients, {PROJECT: project.pk})
        grants.give(
            ch, roles.builtin("manager"), audience.make(_people([department_manager.pk])), {DEPARTMENT: places[0].pk}
        )

        count = 40 if len(result.people) <= 15 else 2000
        for place in places:
            _requests(ch, place, count // len(places), [member, manager, *background])

        dashboard = Dashboard.objects.create(owner=workspace.owner, name_en=NAME, name_ar="لوحة اختبار الحمل")
        dashboards.share(dashboard, _people(person.pk for person in viewers), [])
        dashboard.save(update_fields=["view_audience", "edit_audience"])
        cards = _cards(dashboard, fields)
    out(f"Made {count:,} requests in {len(places)} departments and a dashboard with {len(cards)} cards.")
    return {
        "id": str(dashboard.pk),
        "cards": [
            {"id": str(card.pk), "name": card.title, "kind": card.kind, "source": card.spec["source"]} for card in cards
        ],
        "viewers": list(zip(ROLES, viewers, strict=True)),
    }


def _request_type(ch, place):
    name = {"en": "Load request " + place.code, "ar": "طلب اختبار الحمل " + place.code}
    request_type = types.create(ch, place, name, {})
    question = {
        "key": "detail",
        "type": "text",
        "field_id": None,
        "label": {"en": "Detail", "ar": "التفاصيل"},
        "help": {"en": "", "ar": ""},
        "required": False,
        "options": [],
    }
    types.save_draft(
        ch,
        request_type,
        {"form": {"sections": [{"key": "request", "title": name, "questions": [question]}]}, "chain": {"steps": []}},
    )
    # The synthetic rows already represent requests in progress. They use a genuine published form without setting up
    # extra resolver roles just to pass the submission workflow during an unattended performance seed.
    request_type.current_version = TypeVersion.objects.create(
        type=request_type, number=1, definition=types._as_version(request_type.draft), published_by=ch.actor.pk
    )
    request_type.state = RequestType.State.PUBLISHED
    request_type.save(update_fields=["current_version", "state", "updated_at"])
    return request_type


def _requests(ch, place, count, requesters):
    project = queues.ensure(place)
    request_type = _request_type(ch, place)
    statuses = {status.standard: status for status in Status.objects.filter(department=place)}
    stages = ("resolved", "closed", "open", "in_progress", "waiting_for_requester")
    priorities = tuple(load_seed.PRIORITIES)
    now = timezone.now()
    items, requests = [], []
    for index in range(count):
        person = requesters[index % len(requesters)]
        status = statuses[stages[index % len(stages)]]
        submitted = now - timedelta(days=index % 90 + 2, hours=index % 23)
        opened = submitted + timedelta(hours=1)
        resolved = opened + timedelta(hours=index % 28 + 1) if status.standard in ("resolved", "closed") else None
        item = Issue(
            project=project,
            workspace_id=project.workspace_id,
            state_id=status.state_id,
            type_id=request_type.item_type.issue_type_id,
            name=f"Synthetic service request {place.code}-{index + 1}",
            sequence_id=index + 1,
            priority=priorities[(index // len(stages) + index) % len(priorities)],
            completed_at=resolved,
            created_by=person,
        )
        items.append(item)
        requests.append(
            Request(
                issue=item,
                type=request_type,
                type_version=request_type.current_version,
                department=place,
                requester=person,
                submitted_by=person,
                status=status,
                submitted_at=submitted,
                opened_at=opened,
                resolved_at=resolved,
                closed_at=resolved + timedelta(hours=1) if status.standard == "closed" else None,
            )
        )
    load_seed._in_batches(Issue, items)
    load_seed._in_batches(
        IssueSequence,
        (
            IssueSequence(issue=item, sequence=item.sequence_id, project=project, workspace_id=project.workspace_id)
            for item in items
        ),
    )
    for request in requests:
        request.save(force_insert=True)


def _cards(dashboard, fields):
    keys = {field.type: f"customproperty_{field.pk}" for field in fields}
    count = {"fn": "count"}

    def data(source="work_items", *, group=None, bucket=None, measures=(count,), **options):
        return {
            "source": source,
            "measures": list(measures),
            "group_by": {"key": group, "bucket": bucket} if group else None,
            **options,
        }

    hours = {"fn": "sum", "key": keys["number"]}
    definitions = (
        ("work-items", "number", data()),
        ("total-estimate", "number", data(measures=(hours,))),
        (
            "request-resolution",
            "number",
            data(
                "requests",
                measures=({"fn": "median", "key": "time_to_resolve_hours"},),
                filters={"status__in": "resolved,closed"},
            ),
        ),
        ("work-by-state", "bar", data(group="state__group")),
        ("estimate-by-project", "bar", data(group="project_id", measures=(hours,))),
        ("requests-by-priority", "bar", data("requests", group="priority")),
        ("due-by-week", "line", data(group="target_date", bucket="week")),
        ("intake-by-week", "line", data("requests", group="submitted_at", bucket="week")),
        ("work-by-priority", "pie", data(group="priority")),
        ("cost-by-project", "table", data(group="project_id", measures=({"fn": "sum", "key": keys["money"]},))),
        (
            "calculated-hours-by-project",
            "table",
            data(group="project_id", measures=({"fn": "sum", "key": keys["formula"]}, count), combine="divide"),
        ),
        (
            "completion-rate",
            "progress",
            data(measures=({"fn": "sum", "key": "completed_items"}, count), combine="divide"),
        ),
    )
    return Card.objects.bulk_create(
        Card(
            dashboard=dashboard,
            kind=kind,
            title=name,
            spec=spec.check(kind, calculation),
            layout={"x": 4 * (index % 3), "y": 4 * (index // 3), "w": 4, "h": 4},
        )
        for index, (name, kind, calculation) in enumerate(definitions)
    )


def remove():
    """Called after the load seed has verified the disposable database and opened a transaction."""
    workspace = Workspace.objects.filter(slug=load_seed.SLUG, owner__email=load_seed.OWNER).first()
    if workspace is None:
        return
    boards = Dashboard.objects.filter(owner_id=workspace.owner_id, name_en=NAME)
    invitations = list(boards.values_list("view_audience_id", flat=True))
    boards.delete()
    Audience.objects.filter(id__in=invitations, grants=None).delete()

    places = Department.objects.filter(
        code__in=DEPARTMENT_CODES, name_en__startswith=DEPARTMENT_PREFIX, queue_project__workspace=workspace
    )
    projects = [place.queue_project for place in places.select_related("queue_project")]
    for project in projects:
        project.project_issue.all().delete(soft=False)
    request_types = RequestType.objects.filter(department__in=places)
    kinds = [row.item_type for row in request_types.select_related("item_type__issue_type")]
    if kinds:
        request_types.update(current_version=None, state=RequestType.State.DRAFT)
        with connection.cursor() as cursor:
            cursor.execute("SET LOCAL projectzero.purge = 'on'")
            TypeVersion.objects.filter(type__in=request_types).delete()
            cursor.execute("SET LOCAL projectzero.purge = 'off'")
        request_types.delete()
        for kind in kinds:
            item_fields.delete_type(kind)
    permissions = Grant.objects.filter(department__in=places)
    group_audiences = list(permissions.values_list("audience_id", flat=True))
    permissions.delete()
    Audience.objects.filter(id__in=group_audiences, grants=None).delete()
    places.delete()
    for project in projects:
        project.delete(soft=False)
