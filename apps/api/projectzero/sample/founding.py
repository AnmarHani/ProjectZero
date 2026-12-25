# SPDX-License-Identifier: AGPL-3.0-only

"""The first day: the organization, its people, departments, teams and request types."""

from django.utils import timezone

from projectzero.core import org_settings
from projectzero.org import changes, grants, people, roles, setup
from projectzero.org.models import Department, Person
from projectzero.req.ready_made import READY
from projectzero.sample import people as cast
from projectzero.sample import requests
from projectzero.sample.clock import at, start_history
from projectzero.sample.company import CURRENCY, FOUNDED, WEEK, ZONE, only
from projectzero.sample.web import Visitor
from plane.db.models import Profile, User, WorkspaceUserProperties


def found(company):
    names = [cast.PEOPLE[cast.OWNER][number] for number in (0, 1)]
    first, last = names[company.language == "ar"]
    with at(company.days.moment(FOUNDED)):
        start_history(timezone.now())
        owner, workspace = setup.found(
            setup.new_code(),
            organization=company.t(cast.COMPANY),
            first_name=first,
            last_name=last,
            email=f"{cast.OWNER}@{cast.DOMAIN}",
            password=company.password,
            language=company.language,
            timezone=ZONE,
        )
        org_settings.update(owner, {"currency": CURRENCY})
        users = {cast.OWNER: owner} | {
            key: _employ(company, workspace, key) for key in cast.PEOPLE if key != cast.OWNER
        }
    company.people = {key: Visitor(user, workspace.slug, company.language) for key, user in users.items()}
    with at(company.days.moment(FOUNDED, 10)):
        _departments(company)


def _employ(company, workspace, key):
    first, last = cast.PEOPLE[key][company.language == "ar"]
    user = User.objects.create_user(
        username=key,
        email=f"{key}@{cast.DOMAIN}",
        password=company.password,
        is_email_verified=True,
        first_name=first,
        last_name=last,
        display_name=f"{first} {last}",
        user_timezone=ZONE,
    )
    Profile.objects.update_or_create(
        user=user, defaults={"language": company.language, "is_onboarded": True, "last_workspace_id": workspace.id}
    )
    WorkspaceUserProperties.objects.get_or_create(workspace=workspace, user=user)
    return user


def _departments(company):
    owner = company.people[cast.OWNER]
    starts, days = WEEK[company.language]
    owner.ours("put", "settings/working-days/", {"week_starts": starts, "working_days": days, "holidays": []})
    wanted = [{"key": key, "manager": company.people[who].id} for key, (_, who) in cast.DEPARTMENTS.items()]
    owner.ours("post", "setup/departments/", {"departments": wanted, "with_types": True})
    codes = {code: key for key, (code, _) in cast.DEPARTMENTS.items()}
    for row in Department.objects.all():
        key = codes[row.code]
        company.departments[key] = str(row.id)
        types = company.head(key).ours("get", f"departments/{row.id}/request-types/")["results"]
        company.types[key] = _as_written(key, types)
    with changes.change(owner.user, "Sample") as ch:
        grants.give(ch, roles.builtin("admin"), only(company, cast.ADMIN), {"organization": True})
        for key, (*_, code, manager) in cast.PEOPLE.items():
            if manager:
                person = Person.objects.get(user_id=company.people[key].id)
                people.set_manager(ch, person, company.people[manager].user)
    for key, (*_, code, _manager) in cast.PEOPLE.items():
        if key != cast.DEPARTMENTS[codes[code]][1]:
            here = company.departments[codes[code]]
            owner.ours("post", f"departments/{here}/members/", {"person": company.people[key].id})
    for name, code, members in cast.TEAMS:
        en, ar = name
        body = {"name": {"en": en, "ar": ar}, "department": company.departments[codes[code]]}
        team = owner.ours("post", "teams/", body)["id"]
        for key in members:
            owner.ours("post", f"teams/{team}/members/", {"person": company.people[key].id})
        owner.ours("patch", f"teams/{team}/members/", {"person": company.people[members[0]].id, "is_lead": True})
    _request_types(company)


def _as_written(department, rows):
    """The types in the order of the ready-made file, whatever order the list has."""
    ids = {name: row["id"] for row in rows for name in _names(row["name"])}
    return [
        ids[type["name"]["en"]] if type["name"]["en"] in ids else ids[type["name"]["ar"]]
        for type in READY[department]["types"]
    ]


def _names(name):
    return name.values() if isinstance(name, dict) else [name]


def _request_types(company):
    """Approval steps, times to answer, and who else resolves them."""
    owner = company.people[cast.OWNER]
    with changes.change(owner.user, "Sample") as ch:
        for department, helpers in requests.RESOLVERS.items():
            for type in company.types[department]:
                grants.give(ch, roles.builtin("resolver"), only(company, *helpers), {"type": type})
    for department, types in company.types.items():
        head = company.head(department)
        for number, type in enumerate(types):
            steps = requests.STEPS.get((department, number), ())
            targets = requests.TARGETS.get((department, number))
            if not steps and not targets:
                continue
            draft = head.ours("get", f"request-types/{type}/")["draft"]
            draft["chain"]["steps"] = [
                {
                    "key": role,
                    "name": dict(zip(("en", "ar"), requests.STEP_NAMES[role], strict=True)),
                    "rule": "any",
                    "approvers": [{"kind": "role", "role": role}],
                }
                for role in steps
            ]
            if targets:
                kinds = ("response", "resolution")
                draft["targets"] = {
                    priority: {kind: hours * 60 for kind, hours in zip(kinds, both, strict=True)}
                    for priority, both in targets.items()
                }
            head.ours("patch", f"request-types/{type}/", {"draft": draft})
            head.ours("post", f"request-types/{type}/publish/")
