# SPDX-License-Identifier: AGPL-3.0-only

"""The migration to the one rule, on a database that was filled under the old rule. What the old rule
gave is read by the SQL of the migration itself, and what the new one gives by the code."""

import importlib
from collections import defaultdict
from types import SimpleNamespace

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from projectzero.core.audit_models import AuditEntry
from projectzero.items.field_models import Field, FieldRole
from projectzero.org import access, changes, departments
from projectzero.org.access import compare
from projectzero.org.audience import members
from projectzero.org.access.compare import Row
from projectzero.org.models import DepartmentMember, Grant, ProjectPlace, Role, Team, TeamMember
from projectzero.req.models import RequestType
from projectzero.tests.desk import as_if, desk, person, publish, send, staff, step, with_steps, write  # noqa: F401
from projectzero.tests.give import lend
from plane.db.models import Notification, Project, ProjectMember, User

# With real transactions, because each migration has one of its own and finds the rows that others saved.
pytestmark = [pytest.mark.unit, pytest.mark.django_db(transaction=True), pytest.mark.feature("access")]

ONE_RULE = importlib.import_module("projectzero.req.migrations.0007_one_rule")
# Where the data migration starts: the tables of the new rule are there, and nothing is converted yet.
OLD = [("pz_req", "0006_teams"), ("pz_org", "0013_one_rule_tables")]
RESOLVE, READ_ALL = "dept.requests.resolve", "dept.requests.read_all"


def migrate(to=None):
    """To the newest without `to`. Returns the models as they are there."""
    executor = MigrationExecutor(connection)
    to = to or executor.loader.graph.leaf_nodes()
    executor.migrate(to)
    return executor.loader.project_state(to).apps


def rows(sql):
    with connection.cursor() as cursor:
        cursor.execute(sql)
        return {Row(str(user), kind, target, level) for user, kind, target, level in cursor.fetchall()}


def team(name, *members):
    with changes.automatic():
        made = Team.objects.create(name_en=name)
        for member in members:
            TeamMember.objects.create(team=made, user=member)
    return made


@pytest.fixture
def old(desk, staff, workspace, make_user, request):  # noqa: F811
    """Every kind of row of the comparison, and each case of design 6.8, written with the tables and roles of the old
    rule. What does not depend on the rule (people, places, requests) is made before, with today's code."""
    names = ("Salma", "Yusuf", "Rami", "Nour", "Dana", "Ali", "Gone")
    people = {name: make_user(f"{name.lower()}.m@example.com", display_name=name) for name in names}
    people.update(staff, Mona=desk.mona, Omar=desk.omar, Sara=desk.sara)
    it = desk.it
    with changes.change(workspace.owner) as ch:
        hr = departments.create(ch, code="HR", name_en="HR")
    with changes.automatic():
        DepartmentMember.objects.create(department=it, user=people["Dana"])
    leads, service = team("IT leads", people["Nour"]), team("Service desk", people["Yusuf"], people["Ali"])
    web, app, net, pay = (
        Project.objects.create(name=code, identifier=code, workspace=workspace, network=0)
        for code in ("WEB", "APP", "NET", "PAY")
    )
    with changes.automatic():
        ProjectPlace.objects.create(project=net, department=it)
        ProjectPlace.objects.create(project=pay, department=hr)
    software = publish(desk.mona, it, {"en": "Software", "ar": ""})
    # The lists of the old rule are written below; this one only lets it be published.
    salary = publish(desk.mona, hr, {"en": "Salary certificate", "ar": ""}, resolvers=[person(people["Nour"])])
    opened = send(desk.sara, desk.laptop)
    on_software = send(desk.sara, software)
    write(desk.sara, desk.laptop)
    as_if(send(people["Dana"], desk.laptop), opened_at=None)
    for_admins = as_if(send(people["Ali"], desk.laptop), admins_can_read=True)
    waiting = send(desk.sara, publish(desk.mona, it, form=with_steps(step("one", person(people["Huda"])))))
    lend(people["Adam"], on_software.pk, granted_by=people["Adam"])
    limited = Field.objects.create(scope_type="project", type="text", name_en="Budget", project=app)
    of_it = Field.objects.create(scope_type="department", type="text", name_en="Asset", department=it)

    was = migrate(OLD)
    request.addfinalizer(migrate)  # whatever happens, the next test finds the tables it needs

    def model(name, app="pz_org"):
        return was.get_model(app, name).objects

    role = {each.key: each for each in model("Role").filter(is_builtin=True)}

    def audience(*lines):
        made = model("Audience").create()
        for line in lines:
            model("AudienceEntry").create(audience=made, **line)
        return made

    def by_name(*users):
        return [{"kind": "person", "user_id": user.id} for user in users]

    projected = defaultdict(int)

    def give(role, lines, **place):
        [(kind, id)] = place.items()
        column = {} if kind == "organization" else {f"{kind}_id": id}
        given = audience(*lines)
        model("Grant").create(role=role, audience=given, place_type=kind, **column)
        if kind == "project" and role.tier and id != it.queue_project_id:
            for user_id in members(given.id):
                projected[id, user_id] = max(projected[id, user_id], role.tier)

    def custom(place_type, *keys):
        tier = 5 if place_type == "project" else None
        return model("Role").create(name_en=" ".join(keys), place_type=place_type, permissions=list(keys), tier=tier)

    give(role["department_manager"], by_name(people["Salma"]), department=it.id)  # design 6.8, row 1
    give(role["department_manager"], [{"kind": "team", "team_id": leads.id}], department=hr.id)  # row 2
    give(role["resolver"], by_name(people["Yusuf"]), department=it.id)  # row 4
    give(custom("department", RESOLVE, "project.read"), by_name(people["Rami"]), department=it.id)  # row 5
    give(
        custom("department", "dept.requests.submit_for"),
        [{"kind": "department", "department_id": it.id}],
        department=it.id,
    )
    give(role["org_admin"], by_name(people["Adam"]), organization=True)
    give(custom("organization", "org.audit.read", READ_ALL, "project.read"), by_name(people["Lina"]), organization=True)
    give(role["department_manager"], by_name(people["Gone"]), department=it.id)
    give(role["project_manager"], by_name(people["Salma"]), project=web.id)
    give(role["member"], by_name(people["Dana"]), project=web.id)
    give(role["viewer"], [{"kind": "everyone"}], project=app.id)
    give(
        custom("project", "project.read", "project.money.read"),
        [{"kind": "team", "team_id": service.id}],
        project=app.id,
    )
    give(role["project_manager"], by_name(people["Gone"]), project=app.id)
    give(role["project_manager"], by_name(people["Huda"]), project=it.queue_project_id)
    give(role["member"], by_name(people["Ali"]), project=net.id)
    give(role["project_manager"], [{"kind": "team", "team_id": leads.id}], project=pay.id)
    # What the projector wrote for those grants: Plane opens a project only to its members.
    ProjectMember.objects.bulk_create(
        ProjectMember(project_id=project, member_id=user, role=tier, workspace=workspace)
        for (project, user), tier in projected.items()
    )
    # Of today's model: the table is the same, and the old state of `pz_org` knows no `pz_items`.
    FieldRole.objects.create(field_id=limited.id, role_id=role["project_manager"].id, can_view=True)
    FieldRole.objects.create(field_id=of_it.id, role_id=role["resolver"].id, can_view=True)
    FieldRole.objects.create(field_id=of_it.id, role_id=role["department_manager"].id, can_edit=True)
    lists = {
        software.id: {"resolver_audience": audience({"kind": "team", "team_id": service.id})},
        salary.id: {
            "requester_audience": audience({"kind": "team", "team_id": leads.id}),
            "resolver_audience": audience({"kind": "team", "team_id": leads.id}),
            "viewer_audience": audience(*by_name(people["Dana"])),
        },
        desk.laptop.id: {"viewer_audience": audience({"kind": "department", "department_id": it.id})},
    }
    for id, values in lists.items():
        model("RequestType", "pz_req").filter(id=id).update(**values)
    User.objects.filter(id=people["Gone"].id).update(is_active=False)
    found = SimpleNamespace(**locals())
    found.snapshot = rows(ONE_RULE.OLD_RULE)
    return found


def test_nobody_gains_and_the_expected_losses_are_recorded(old):
    migrate()
    people, it = old.people, old.it
    assert compare.stored() == old.snapshot
    assert {row.kind for row in old.snapshot} == {
        "project",
        "request",
        "resolves",
        "requests_to",
        "permission",
        "manages",
        "field",
    }
    found = compare.differences(old.snapshot, compare.after(), compare.below)
    assert found.gains == []
    names = {str(user.id): name for name, user in people.items()}
    assert [(names[row.user_id], row.kind, row.target_id, row.level) for row in found.losses] == [
        ("Rami", "permission", f"department:{it.id}", RESOLVE)
    ], "eligible to resolve, and on no list"
    [entry] = AuditEntry.objects.filter(action="access.rule_changed")
    assert entry.target_id == str(people["Rami"].id)
    assert entry.before == {"lost": [f"permission IT ({RESOLVE})"]}


def test_the_built_in_roles_and_what_points_at_them(old):
    migrate()
    builtin = dict(Role.objects.filter(is_builtin=True).values_list("key", "tier"))
    assert builtin == {
        "requester": None,
        "reader": 5,
        "editor": 15,
        "resolver": None,
        "maintainer": 20,
        "manager": 20,
        "admin": None,
        "owner": None,
    }
    manager = Role.objects.get(key="manager")
    assert Grant.objects.filter(project=old.web.id, role=manager, revoked_at=None).exists(), "was Project manager"
    assert FieldRole.objects.get(field=old.limited).role == manager
    assert set(FieldRole.objects.filter(field=old.of_it).values_list("role__key", "can_view", "can_edit")) == {
        ("resolver", True, False),
        ("manager", False, True),
    }
    rami, lina = (Role.objects.get(grants__audience__entries__user=old.people[name]) for name in ("Rami", "Lina"))
    assert rami.permissions == [], "a key that only made him eligible, and one that meant nothing there"
    assert (lina.permissions, lina.tier) == (["org.audit.read"], None), "keys that meant nothing there are gone"


def test_the_lists_of_a_type_are_roles_on_it(old):
    migrate()
    people = old.people

    def on(type, key):
        grants = Grant.objects.filter(type=type.id, role__key=key, revoked_at=None)
        return sorted(
            (entry.kind, entry.user and entry.user.display_name, entry.team and entry.team.name_en)
            for grant in grants
            for entry in grant.audience.entries.all()
        )

    assert on(old.software, "resolver") == [("person", "Yusuf", None)], (
        "Ali is in the team without the role, so the team's line became Yusuf's"
    )
    assert on(old.salary, "resolver") == [("team", None, "IT leads")]
    assert on(old.salary, "requester") == [("team", None, "IT leads")]
    assert on(old.salary, "reader") == [("person", "Dana", None)]
    assert on(old.desk.laptop, "reader") == [("department", None, None)]
    assert on(old.desk.laptop, "resolver") == [("person", "Omar", None)]
    on_departments = Grant.objects.filter(role__key="resolver", place_type="department")
    assert not on_departments.filter(revoked_at=None).exists()
    revoked = AuditEntry.objects.filter(
        action="grant.revoked", target_id__in=[str(id) for id in on_departments.values_list("id", flat=True)]
    )
    assert revoked.count() == on_departments.count() == 3, "Yusuf's and Omar's on IT, Nour's on HR"
    assert access.can(people["Yusuf"].id, RESOLVE, {"type": old.software.id})
    assert not access.can(people["Yusuf"].id, RESOLVE, {"type": old.desk.laptop.id})
    assert access.can(people["Salma"].id, RESOLVE, {"type": old.desk.laptop.id}), "allowed: she read them all"


def test_a_project_that_would_open_goes_back_among_the_shared_ones(old):
    migrate()
    assert ProjectPlace.objects.get(project=old.net).department is None, "Salma would have gained it"
    assert ProjectPlace.objects.get(project=old.pay).department_id == old.hr.id, "nobody gains anything"
    [entry] = AuditEntry.objects.filter(action="project.moved")
    assert (entry.target_id, entry.before, entry.after) == (
        str(old.net.id),
        {"department": str(old.it.id), "folder": None},
        {"department": None, "folder": None},
    )
    told = Notification.objects.filter(title="NET was taken out of IT")
    assert sorted(told.values_list("receiver__display_name", flat=True)) == ["Mona", "Salma"]
    every = set(RequestType.objects.values_list("department", flat=True)) | {old.it.id, old.hr.id}
    defaults = Grant.objects.filter(role__key="reader", place_type="department", revoked_at=None)
    assert set(defaults.values_list("department", flat=True)) >= every


def _keeps_every_key(m):
    for role in m.Role.objects.filter(is_builtin=False):
        m.Role.objects.filter(pk=role.pk).update(tier=ONE_RULE.tier_of(role.permissions), place_type=None)


@pytest.mark.parametrize("row", [3, 4, 5])
def test_a_migration_that_would_open_anything_refuses_itself(old, monkeypatch, row):
    """Design 6.8, rows 3 to 5: a conversion that goes wrong in one place, and the comparison that catches it."""
    defaults = ONE_RULE._defaults

    def wrong(m, roles):  # Nour reads every request of HR, and of no other department
        defaults(m, roles)
        laptop = m.RequestType.objects.get(id=old.desk.laptop.id)
        ONE_RULE._give(m, roles["resolver"], [{"kind": "team", "team_id": old.leads.id}], {"type": laptop})

    named, kept = {3: "Nour", 4: "Yusuf", 5: "Rami"}[row], compare.stored()
    # Undone before the fixture migrates forward again at the end.
    with monkeypatch.context() as patched:
        if row == 3:
            patched.setattr(ONE_RULE, "_defaults", wrong)
        if row == 4:
            patched.setattr(ONE_RULE, "_revoke", lambda grant: None)
        if row == 5:
            patched.setattr(ONE_RULE, "_custom_roles", _keeps_every_key)
        with pytest.raises(ONE_RULE.Gained, match=f"{named}: resolves New laptop"):
            migrate()
    assert Role.objects.filter(key="department_manager").exists(), "nothing of it is kept"
    assert compare.stored() == kept
