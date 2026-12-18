# SPDX-License-Identifier: AGPL-3.0-only

"""Made-up people, projects and work items for the load test (NFR-01, NFR-02), and taking them out again.

Everything it makes can be found by its marks: addresses at `load.test`, projects whose code starts with `LD` and whose
name starts with "Load test", and organization fields whose English name starts with "Load ". Nothing else is touched.

Work items and values are written in batches and not through Plane's views or `orgdesk.items.values`: that would take
hours for 100,000 items. The rows are those that the views write; what the views also do around them, such as
activity entries and notices, is left out, because nobody reads it in the test.
"""

import json
import os
import random
import string
import uuid
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from importlib import import_module
from itertools import islice

from django.conf import settings
from django.contrib.auth import BACKEND_SESSION_KEY, HASH_SESSION_KEY, SESSION_KEY
from django.db import connection, transaction
from django.utils import timezone

from orgdesk.core.permissions import ORGANIZATION
from orgdesk.items.field_models import Field, FieldOption, Value
from orgdesk.org import audience, changes, projector, roles
from orgdesk.org.models import Audience, Grant
from orgdesk.org.workspace import the_workspace
from plane.db.models import (
    Issue,
    IssueAssignee,
    IssueSequence,
    Profile,
    Project,
    ProjectIdentifier,
    State,
    User,
)
from plane.db.models.state import DEFAULT_STATES

DOMAIN = "load.test"
CODE = "LD"
PROJECT_NAME = "Load test"
FIELD_NAME = "Load "
# How many projects each person works in, as a member.
PROJECTS_EACH = 3
BATCH = 5000
SESSION_DAYS = 2

# Ten fields of the kinds that lists sort and group by and cards count.
FIELDS = (
    ("text", "Load code", "رمز الحمل"),
    ("number", "Load hours", "ساعات الحمل"),
    ("money", "Load cost", "تكلفة الحمل"),
    ("date", "Load review date", "تاريخ مراجعة الحمل"),
    ("dropdown", "Load stage", "مرحلة الحمل"),
    ("person", "Load reviewer", "مراجع الحمل"),
    ("checkbox", "Load signed off", "اعتماد الحمل"),
    ("rating", "Load score", "تقييم الحمل"),
    ("progress", "Load progress", "تقدم الحمل"),
    ("link", "Load source", "مصدر الحمل"),
)
STAGES = (
    ("Draft", "مسودة", "#8b8d98"),
    ("Review", "مراجعة", "#3e63dd"),
    ("Approved", "معتمد", "#30a46c"),
    ("On hold", "معلّق", "#f76b15"),
    ("Closed", "مغلق", "#6f6e77"),
)
WORDS = (
    "invoice review contract budget report meeting supplier audit training launch survey design budget plan "
    "renewal payment order hiring onboarding policy update request schedule campaign quote delivery"
).split()
# How the made-up items are spread over the state groups and priorities.
GROUPS = {"backlog": 15, "unstarted": 25, "started": 25, "completed": 30, "cancelled": 5}
PRIORITIES = {"none": 30, "low": 25, "medium": 25, "high": 15, "urgent": 5}


@dataclass(frozen=True)
class Size:
    people: int = 250
    projects: int = 20
    items: int = 100_000


class Refused(Exception):
    """Said to the person who runs the command, in English."""


def what(size):
    return (
        f"{size.people} people at @{DOMAIN}, {size.projects} projects named {PROJECT_NAME} 01 and on, "
        f"{size.items:,} work items in them and {len(FIELDS)} organization fields with a value on every item"
    )


def is_there():
    return Project.all_objects.filter(identifier__startswith=CODE, name__startswith=PROJECT_NAME).exists()


def make(size, *, out=print, seed=78):
    """Everything at once, in the order that the projector needs. `out` is told what is done, one line at a time."""
    if is_there():
        raise Refused("The load test's data is already here. Take it out with --remove first.")
    if size.people < 1 or size.projects < 1 or size.items < 0:
        raise Refused("Give at least one person and one project.")
    rng = random.Random(seed)
    workspace = the_workspace()
    people = _people(size.people)
    out(f"Made {len(people)} people.")
    projects = _projects(workspace, size.projects)
    members = _members(people, projects, rng)
    out(f"Made {len(projects)} projects with their members.")
    fields = _fields()
    out(f"Made {len(fields)} fields.")
    share, rest = divmod(size.items, len(projects))
    for number, project in enumerate(projects):
        count = share + (number < rest)
        with transaction.atomic():
            issues = _issues(workspace, project, members[project.id], count, rng)
            _values(fields, issues, members[project.id], rng)
        out(f"{project.identifier}: {count:,} work items with their values.")
    return SeedResult(people, projects, members)


@dataclass
class SeedResult:
    people: list
    projects: list
    members: dict


def remove(*, out=print):
    """Takes out everything the seed made, also after a seed that stopped half way."""
    projects = Project.all_objects.filter(identifier__startswith=CODE, name__startswith=PROJECT_NAME)
    fields = Field.objects.filter(scope_type=ORGANIZATION, name_en__startswith=FIELD_NAME, help_en=_HELP)
    people = User.objects.filter(email__iendswith=f"@{DOMAIN}")
    ids = list(people.values_list("id", flat=True))
    with transaction.atomic(), changes.automatic():
        # The values first: an option may not go while a value still names it.
        Value.objects.filter(field__in=fields).delete()
        Value.objects.filter(issue__project__in=projects).delete()
        FieldOption.objects.filter(field__in=fields).delete()
        counts = {"fields": fields.delete()[1].get(Field._meta.label, 0)}
        grants = Grant.objects.filter(audience__entries__user__in=ids)
        audiences = list(grants.values_list("audience", flat=True))
        grants.delete()
        Audience.objects.filter(id__in=audiences).delete()
        counts["projects"] = projects.count()
        for project in projects:
            project.delete(soft=False)
        counts["people"] = len(ids)
        people.delete()
    out(f"Took out {counts['people']} people, {counts['projects']} projects and {counts['fields']} fields.")
    return counts


def sessions(result, count, path):
    """Signs in `count` of the people and writes what the load test needs to `path`, which only the owner may read.

    These sessions open only the load test's own projects, and they end when `remove` takes the people out.
    """
    engine = import_module(settings.SESSION_ENGINE)
    workspace = the_workspace()
    chosen = result.people[:count]
    written = []
    for person in chosen:
        store = engine.SessionStore()
        store[SESSION_KEY] = str(person.pk)
        store[BACKEND_SESSION_KEY] = settings.AUTHENTICATION_BACKENDS[0]
        store[HASH_SESSION_KEY] = person.get_session_auth_hash()
        store.set_expiry(timedelta(days=SESSION_DAYS))
        store.save()
        places = [project for project in result.projects if person.id in result.members[project.id]]
        written.append(
            {
                "cookie": store.session_key,
                "user": str(person.id),
                "projects": [
                    {
                        "id": str(project.id),
                        "items": [
                            str(id)
                            for id in Issue.objects.filter(project=project)
                            .order_by("-created_at")
                            .values_list("id", flat=True)[:50]
                        ],
                    }
                    for project in places
                ],
            }
        )
    plan = {
        "slug": workspace.slug,
        "cookie_name": settings.SESSION_COOKIE_NAME,
        "fields": [str(id) for id in _made_fields().values_list("id", flat=True)],
        "sessions": written,
    }
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w") as file:
        json.dump(plan, file, indent=1)
    return plan


_HELP = "Made by od_load_seed for the load test."


def _made_fields():
    return Field.objects.filter(scope_type=ORGANIZATION, name_en__startswith=FIELD_NAME, help_en=_HELP).order_by(
        "created_at"
    )


def _people(count):
    made = []
    for number in range(1, count + 1):
        name = f"Load {number:03}"
        user = User.objects.create(
            email=f"person-{number:03}@{DOMAIN}",
            username=uuid.uuid4().hex,
            first_name="Load",
            last_name=f"{number:03}",
            display_name=name,
            is_active=True,
            is_password_autoset=True,
        )
        user.set_unusable_password()
        user.save(update_fields=["password"])
        Profile.objects.create(user=user, language="ar" if number % 2 else "en", is_onboarded=True)
        made.append(user)
    return made


def _code(number):
    """Letters only, as a project's code is: LDAA, LDAB and so on."""
    code = ""
    while True:
        number, rest = divmod(number, 26)
        code = string.ascii_uppercase[rest] + code
        if not number:
            return CODE + code.rjust(2, "A")


def _projects(workspace, count):
    made = []
    for number in range(count):
        project = Project.objects.create(
            name=f"{PROJECT_NAME} {number + 1:02}", identifier=_code(number), workspace=workspace, network=0
        )
        ProjectIdentifier.objects.create(name=project.identifier, project=project, workspace=workspace)
        State.objects.bulk_create(
            State(
                name=state["name"],
                color=state["color"],
                sequence=state["sequence"],
                group=state["group"],
                default=state.get("default", False),
                project=project,
                workspace=workspace,
            )
            for state in DEFAULT_STATES
        )
        made.append(project)
    return made


def _members(people, projects, rng):
    """Each person works in a few projects, as a member, through one grant per project as a grant gives it."""
    chosen = {project.id: [] for project in projects}
    for number, person in enumerate(people):
        first = number % len(projects)
        for step in range(min(PROJECTS_EACH, len(projects))):
            chosen[projects[(first + step) % len(projects)].id].append(person)
    member = roles.builtin("editor")
    with changes.automatic():
        for project in projects:
            entries = [{"kind": "person", "id": person.id} for person in chosen[project.id]]
            if entries:
                Grant.objects.create(
                    role=member, audience=audience.make(entries), **Grant.columns({"project": project.id})
                )
    projector.project([person.id for person in people])
    return {id: {person.id for person in everyone} for id, everyone in chosen.items()}


def _fields():
    made = []
    for kind, en, ar in FIELDS:
        config = {"currency": "SAR"} if kind == "money" else {}
        field = Field.objects.create(
            scope_type=ORGANIZATION, type=kind, name_en=en, name_ar=ar, help_en=_HELP, config=config
        )
        if kind == "dropdown":
            FieldOption.objects.bulk_create(
                FieldOption(field=field, name_en=en, name_ar=ar, color=color, position=position)
                for position, (en, ar, color) in enumerate(STAGES)
            )
        made.append(field)
    return made


def _pick(rng, weights):
    return rng.choices(list(weights), weights=list(weights.values()))[0]


def _issues(workspace, project, member_ids, count, rng):
    states = {state.group: state for state in State.objects.filter(project=project)}
    member_ids = sorted(member_ids) or [None]
    today = timezone.localdate()
    now = timezone.now()
    made, assignees, sequences = [], [], []
    for number in range(1, count + 1):
        group = _pick(rng, GROUPS)
        title = " ".join(rng.choice(WORDS) for _ in range(rng.randint(2, 5))).capitalize()
        start = today + timedelta(days=rng.randint(-120, 60)) if rng.random() < 0.7 else None
        due = start + timedelta(days=rng.randint(1, 45)) if start and rng.random() < 0.85 else None
        issue = Issue(
            id=uuid.uuid4(),
            project=project,
            workspace=workspace,
            state=states[group],
            name=f"{title} {number}",
            description_html=f"<p>{title}.</p>",
            description_stripped=f"{title}.",
            priority=_pick(rng, PRIORITIES),
            start_date=start,
            target_date=due,
            sequence_id=number,
            sort_order=65535 + number * 10000,
            completed_at=now if group == "completed" else None,
            created_by_id=rng.choice(member_ids),
        )
        made.append(issue)
        sequences.append(IssueSequence(issue=issue, sequence=number, project=project, workspace=workspace))
        for person in rng.sample(member_ids, k=min(len(member_ids), rng.choice((0, 1, 1, 1, 2)))):
            if person:
                assignees.append(IssueAssignee(issue=issue, assignee_id=person, project=project, workspace=workspace))
    for model, rows in ((Issue, made), (IssueSequence, sequences), (IssueAssignee, assignees)):
        _in_batches(model, rows)
    _spread_created(project, count, now)
    return made


def _spread_created(project, count, now):
    """Older numbers were made earlier, so that "newest first" and "oldest first" give different pages. Saving
    gives every row the moment of saving."""
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE issues SET created_at = %(now)s - make_interval(mins => %(count)s - sequence_id), "
            "updated_at = %(now)s - make_interval(mins => %(count)s - sequence_id) WHERE project_id = %(project)s",
            {"now": now, "count": count, "project": project.id},
        )


def _values(fields, issues, member_ids, rng):
    stages = {
        field.id: list(field.options.values_list("id", flat=True)) for field in fields if field.type == "dropdown"
    }
    member_ids = sorted(member_ids)
    today = timezone.localdate()
    rows = []
    for issue in issues:
        for field in fields:
            value = Value(field=field, issue=issue)
            match field.type:
                case "text":
                    value.value_text = f"{issue.project.identifier}-{rng.randint(1000, 9999)}"
                case "number":
                    value.value_number = Decimal(rng.randint(0, 4000)) / 10
                case "money":
                    value.value_number = Decimal(rng.randint(0, 5_000_000)) / 100
                case "date":
                    value.value_date = today + timedelta(days=rng.randint(-200, 200))
                case "dropdown":
                    value.value_option_id = rng.choice(stages[field.id])
                case "person":
                    if not member_ids:
                        continue
                    value.value_person_id = rng.choice(member_ids)
                case "checkbox":
                    value.value_bool = rng.random() < 0.4
                case "rating":
                    value.value_number = Decimal(rng.randint(1, 5))
                case "progress":
                    value.value_number = Decimal(rng.randint(0, 100))
                case "link":
                    value.value_text = f"https://example.com/load/{issue.id}"
            rows.append(value)
    _in_batches(Value, rows)


def _in_batches(model, rows):
    if not rows:
        return
    rows = iter(rows)
    while batch := list(islice(rows, BATCH)):
        model.objects.bulk_create(batch, batch_size=BATCH)
