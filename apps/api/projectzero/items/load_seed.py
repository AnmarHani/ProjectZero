# SPDX-License-Identifier: AGPL-3.0-only

"""Made-up people, projects and work items for the load test, and taking them out again.

The seed uses reserved usernames at example.org, project codes starting with LD and marked fields.
Only a disposable database with synthetic accounts may be seeded or cleaned up.

Work items and values are written in batches and not through Plane's views or `projectzero.items.values`: that would
take hours for 100,000 items. The rows are those that the views write; what the views also do around them, such as
activity entries and notices, is left out, because nobody reads it in the test.
"""

import json
import os
import random
import re
import string
import uuid
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from importlib import import_module
from itertools import islice

from django.conf import settings
from django.contrib.auth import BACKEND_SESSION_KEY, HASH_SESSION_KEY, SESSION_KEY
from django.contrib.auth.hashers import make_password
from django.db import connection, transaction
from django.utils import timezone

from projectzero.core.models import OrgSettings
from projectzero.core.permissions import ORGANIZATION
from projectzero.items.field_models import Field, FieldOption, Value
from projectzero.org import audience, changes, grants, roles
from projectzero.org.models import Audience, Grant
from projectzero.org.workspace import the_workspace
from plane.db.models import (
    Issue,
    IssueAssignee,
    IssueComment,
    IssueLabel,
    Label,
    IssueSequence,
    Profile,
    Project,
    ProjectIdentifier,
    State,
    User,
    Workspace,
)
from plane.db.models.state import DEFAULT_STATES

DOMAIN = "example.org"
SLUG = "projectzero-load"
OWNER = "load-owner@example.org"
PEOPLE = r"^load-person-[0-9]{3,}@example[.]org$"
EXTRAS = []


def register_extra(fn):
    """Register a one-time extension called with the SeedResult, after the seeded values are in place."""
    if fn not in EXTRAS:
        EXTRAS.append(fn)
    return fn


CODE = "LD"
PROJECT_NAME = "Load test"
FIELD_NAME = "Load "
# How many projects each person works in, as a member.
PROJECTS_EACH = 3
BATCH = 1000
SESSION_DAYS = 2
DASHBOARD_VIEWERS = 3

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
    projects: int = 40
    items: int = 100_000


class Refused(Exception):
    """Said to the person who runs the command, in English."""


def what(size):
    return (
        f"{size.people} people at @{DOMAIN}, {size.projects} projects named {PROJECT_NAME} 01 and on, "
        f"{size.items:,} work items in them and {len(FIELDS)} organization fields with a value on every item"
    )


def _check_database(*, allow_fixtures=True):
    """Allow only the isolated compose test server, checking the database we actually connected to."""
    config = connection.settings_dict
    fixture = settings.SETTINGS_MODULE == "projectzero.settings.test" and re.fullmatch(
        r"test_projectzero(_gw\d+)?", config["NAME"]
    )
    synthetic = (
        settings.SETTINGS_MODULE == "load_settings"
        and config["NAME"] == "projectzero_load"
        and os.environ.get("PZ_SYNTHETIC_LOAD") == "yes"
    )
    if config.get("HOST") != "test-db" or not (fixture or synthetic):
        raise Refused("Use the disposable load database described in docs/development/load-test.md.")
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database()")
        if cursor.fetchone()[0] != config["NAME"]:
            raise Refused("The database does not match the disposable database name.")
    # The removal test supplies its own fixtures in the pytest database only.
    fixtures = getattr(settings, "PZ_LOAD_TEST_FIXTURES", ()) if fixture and allow_fixtures else ()
    for email, username, bot in User.objects.values_list("email", "username", "is_bot"):
        if email in fixtures:
            continue
        if email == OWNER and bot and username == "load-owner":
            continue
        if not re.fullmatch(PEOPLE, email or "") or username != email.split("@")[0]:
            raise Refused("The database contains unrelated accounts. Start with an empty disposable database.")
    if (not fixture or not allow_fixtures) and Workspace.all_objects.exclude(slug=SLUG, owner__email=OWNER).exists():
        raise Refused("Found a workspace outside the synthetic load test.")


def _workspace():
    if not Workspace.objects.exists():
        with transaction.atomic():
            owner = User.objects.create(
                email=OWNER,
                username="load-owner",
                display_name="Load owner",
                is_bot=True,
                is_active=False,
                password=make_password(None),
            )
            Workspace.objects.create(name="Synthetic load", slug=SLUG, owner=owner)
            OrgSettings.get()
    return the_workspace()


def is_there():
    return Project.all_objects.filter(identifier__startswith=CODE, name__startswith=PROJECT_NAME).exists()


def make(size, *, out=print, seed=78, dashboard=False):
    """Everything at once, in the order that the projector needs. `out` is told what is done, one line at a time."""
    _check_database(allow_fixtures=not dashboard)
    if is_there() or User.objects.filter(email__regex=PEOPLE).exists():
        raise Refused("The load test's data is already here. Take it out with --remove first.")
    if size.people < 1 or size.projects < 1 or size.items < 0:
        raise Refused("Give at least one person and one project.")
    if dashboard and (size.people <= DASHBOARD_VIEWERS or size.projects < 10 or size.items < size.projects):
        raise Refused("A dashboard seed needs at least four people, ten projects and one work item per project.")
    rng = random.Random(seed)
    workspace = _workspace()
    people = _people(size.people)
    out(f"Made {len(people)} people.")
    projects = _projects(workspace, size.projects)
    background = people[:-DASHBOARD_VIEWERS] if dashboard else people
    members = _members(background, projects, rng)
    out(f"Made {len(projects)} projects with their members.")
    fields = _fields(dashboard=dashboard)
    formula = None
    if dashboard:
        from projectzero.items import load_dashboard

        formula = load_dashboard.make_formula(fields, _HELP)
        fields.append(formula.field)
    out(f"Made {len(fields)} fields.")
    share, rest = divmod(size.items, len(projects))
    for number, project in enumerate(projects):
        count = share + (number < rest)
        with transaction.atomic():
            issues = _issues(workspace, project, members[project.id], count, rng)
            _values(fields, issues, members[project.id], rng, formula)
        out(f"{project.identifier}: {count:,} work items with their values.")
    result = SeedResult(people, projects, members)
    if dashboard:
        result.dashboard = load_dashboard.make(result, fields, workspace, out)
    for extra in EXTRAS:
        extra(result)
    return result


@dataclass
class SeedResult:
    people: list
    projects: list
    members: dict
    dashboard: dict | None = None


def remove(*, out=print):
    """Takes out everything the seed made, also after a seed that stopped half way."""
    _check_database()
    projects = Project.all_objects.filter(identifier__startswith=CODE, name__startswith=PROJECT_NAME)
    fields = Field.objects.filter(scope_type=ORGANIZATION, name_en__startswith=FIELD_NAME, help_en=_HELP)
    people = User.objects.filter(email__regex=PEOPLE, username__startswith="load-person-")
    ids = list(people.values_list("id", flat=True))
    with transaction.atomic(), changes.automatic():
        from projectzero.items import load_dashboard

        load_dashboard.remove()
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
    _check_database()
    engine = import_module(settings.SESSION_ENGINE)
    workspace = the_workspace()
    available = len(result.people) - (DASHBOARD_VIEWERS if result.dashboard else 0)
    if not 1 <= count <= available:
        raise Refused(f"Choose a background session count between 1 and {available}.")
    chosen = result.people[:count]
    written = []
    for person in chosen:
        places = [project for project in result.projects if person.id in result.members[project.id]]
        written.append(
            {
                "cookie": _session_cookie(engine, person),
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
        "synthetic": True,
        "size": {
            "people": len(result.people),
            "projects": len(result.projects),
            "items": Issue.objects.filter(project__in=result.projects).count(),
        },
        "slug": workspace.slug,
        "cookie_name": settings.SESSION_COOKIE_NAME,
        "fields": [str(id) for id in _made_fields().values_list("id", flat=True)],
        "field_kinds": {kind: str(id) for kind, id in _made_fields().values_list("type", "id")},
        "sessions": written,
    }
    if result.dashboard:
        plan["dashboard"] = result.dashboard | {
            "viewers": [
                {"role": role, "user": str(person.id), "cookie": _session_cookie(engine, person)}
                for role, person in result.dashboard["viewers"]
            ]
        }
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w") as file:
        json.dump(plan, file, indent=1)
    return plan


def _session_cookie(engine, person):
    store = engine.SessionStore()
    store[SESSION_KEY] = str(person.pk)
    store[BACKEND_SESSION_KEY] = settings.AUTHENTICATION_BACKENDS[0]
    store[HASH_SESSION_KEY] = person.get_session_auth_hash()
    store.set_expiry(timedelta(days=SESSION_DAYS))
    store.save()
    return store.session_key


_HELP = "Made by pz_load_seed for the load test."


def _made_fields():
    return Field.objects.filter(scope_type=ORGANIZATION, name_en__startswith=FIELD_NAME, help_en=_HELP).order_by(
        "created_at"
    )


def _people(count):
    made = []
    for number in range(1, count + 1):
        name = f"Load {number:03}"
        user = User.objects.create(
            email=f"load-person-{number:03}@{DOMAIN}",
            username=f"load-person-{number:03}",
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
    for number, project in enumerate(projects):
        if not chosen[project.id]:
            chosen[project.id].append(people[number % len(people)])
    member = roles.builtin("editor")
    with changes.change(the_workspace().owner, "Synthetic load seed") as ch:
        for project in projects:
            entries = [{"kind": "person", "id": person.id} for person in chosen[project.id]]
            if entries:
                grants.give(ch, member, audience.make(entries), {"project": project.id})
    return {id: [person.id for person in everyone] for id, everyone in chosen.items()}


def _fields(*, dashboard=False):
    made = []
    for kind, en, ar in FIELDS:
        if dashboard and kind == "link":
            continue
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
    member_ids = member_ids or [None]
    labels = Label.objects.bulk_create(
        Label(project=project, workspace=workspace, name=name, color=color) for name, _, color in STAGES
    )
    comments, links = [], []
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
        links.append(IssueLabel(project=project, workspace=workspace, issue=issue, label=labels[number % len(labels)]))
        comments.append(
            IssueComment(
                project=project,
                workspace=workspace,
                issue=issue,
                actor_id=issue.created_by_id,
                comment_html=f"<p>Review {number} for {project.identifier}.</p>",
            )
        )
        sequences.append(IssueSequence(issue=issue, sequence=number, project=project, workspace=workspace))
        for person in rng.sample(member_ids, k=min(len(member_ids), rng.choice((0, 1, 1, 1, 2)))):
            if person:
                assignees.append(IssueAssignee(issue=issue, assignee_id=person, project=project, workspace=workspace))
    for model, rows in (
        (Issue, made),
        (IssueSequence, sequences),
        (IssueAssignee, assignees),
        (IssueLabel, links),
        (IssueComment, comments),
    ):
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


def _values(fields, issues, member_ids, rng, formula=None):
    stages = {
        field.id: list(field.options.values_list("id", flat=True)) for field in fields if field.type == "dropdown"
    }
    today = timezone.localdate()
    rows = []
    for issue in issues:
        hours = None
        for field in fields:
            value = Value(field=field, issue=issue)
            match field.type:
                case "text":
                    value.value_text = f"{issue.project.identifier}-{rng.randint(1000, 9999)}"
                case "number":
                    value.value_number = Decimal(rng.randint(0, 4000)) / 10
                    hours = value.value_number
                case "formula":
                    value.value_number = formula.evaluate(hours)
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
                    value.value_text = f"https://example.org/load/{issue.id}"
            rows.append(value)
            if len(rows) == BATCH:
                _in_batches(Value, rows)
                rows.clear()
    _in_batches(Value, rows)


def _in_batches(model, rows):
    if not rows:
        return
    rows = iter(rows)
    while batch := list(islice(rows, BATCH)):
        model.objects.bulk_create(batch, batch_size=BATCH)
