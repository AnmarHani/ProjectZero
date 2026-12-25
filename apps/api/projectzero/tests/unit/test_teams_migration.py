# SPDX-License-Identifier: AGPL-3.0-only

"""Groups became teams. Run on a database that was filled before, as it is on the server of an organization."""

from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.db import DatabaseError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.db.migrations.loader import MigrationLoader
from django.utils import timezone

from projectzero.core import audit, i18n
from projectzero.core.audit import read
from projectzero.core.audit_models import AuditEntry
from projectzero.org import access, changes, invitations, teams
from projectzero.org.access import usage
from projectzero.org.models import AudienceEntry, Grant, Invitation, Team, TeamMember
from projectzero.req import approvers, chain, types
from projectzero.req.models import Assignment, RequestType, TypeVersion
from projectzero.tests.desk import ask_approval, desk, person, publish, staff, step, with_steps  # noqa: F401
from projectzero.tests.give import ORG, give
from plane.db.models import Project, ProjectMember, WorkspaceMemberInvite

# With real transactions, because each migration has one of its own and finds the rows that others saved.
pytestmark = [pytest.mark.unit, pytest.mark.django_db(transaction=True), pytest.mark.feature("departments")]

# What each of the two migrations follows in its own app.
OLD = [
    migration.dependencies[0]
    for (_, name), migration in MigrationLoader(None).disk_migrations.items()
    if name.endswith("_teams")
]


def migrate(to=None):
    """To the newest without `to`. Returns the models as they are there."""
    executor = MigrationExecutor(connection)
    to = to or executor.loader.graph.leaf_nodes()
    executor.migrate(to)
    return executor.loader.project_state(to).apps


def rows(sql, *values):
    with connection.cursor() as cursor:
        cursor.execute(sql, values)
        return cursor.fetchall()


@pytest.fixture
def filled(desk, staff, workspace, request):  # noqa: F811
    """What was there before: two groups with the same name, Finance with Huda in it and the empty one, and every kind
    of row that names one of them. Written with the tables and the words of that time."""
    web = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
    give(staff["Adam"], "admin", ORG)
    by_name = step("one", person(staff["Huda"]), rule="any")
    with_chain = publish(desk.mona, desk.it, form=with_steps(by_name), resolvers=[person(desk.omar)])
    asked = ask_approval(desk, by_name)
    was = migrate(OLD)
    request.addfinalizer(migrate)  # whatever happens, the next test finds the tables it needs

    def model(name, app="pz_org"):
        return was.get_model(app, name).objects

    finance, twin = (model("Group").create(name_en="Finance", name_ar="المالية") for _ in range(2))
    model("GroupMember").create(group=finance, user_id=staff["Huda"].id)
    audience = model("Audience").create()
    for entry in ({"kind": "group", "group": finance}, {"kind": "person", "user_id": desk.omar.id}):
        model("AudienceEntry").create(audience=audience, **entry)
    viewer = model("Role").get(key="viewer")
    grant = model("Grant").create(role=viewer, audience=audience, place_type="project", project_id=web.id)
    # What the projector wrote for that grant: Plane opens a project only to its members.
    for user in (staff["Huda"], desk.omar):
        ProjectMember.objects.create(project=web, member=user, role=5, workspace=workspace)
    everyone = model("Audience").create()
    model("AudienceEntry").create(audience=everyone, kind="everyone")

    line = {"kind": "group", "id": str(finance.id)}
    manager = {"kind": "role", "role": "department_manager"}
    mixed = with_steps(step("one", person(staff["Lina"]), line, rule="any"), step("two", manager, line))
    old_type = model("RequestType", "pz_req").get(id=with_chain.id)
    old_type.viewer_audience = audience
    old_type.draft = mixed
    old_type.current_version = model("TypeVersion", "pz_req").create(
        type=old_type, number=2, definition=mixed | {"targets": None}, published_by=desk.mona.id
    )
    old_type.save()
    [assignment] = model("Assignment", "pz_req").filter(request_id=asked.pk)
    assignment.sources = [line | {"instead_of": str(desk.sara.id)}, manager]
    assignment.save()

    invite = WorkspaceMemberInvite.objects.create(workspace=workspace, email="new@example.com", token="x")
    preset = {"manager": None, "groups": [str(finance.id)], "departments": [], "grants": [], "locale": "ar"}
    model("Invitation").create(
        invite_id=invite.id,
        token_hash=invitations._hash("secret"),
        expires_at=timezone.now() + timedelta(days=1),
        preset=preset,
        invited_by_id=staff["Adam"].id,
    )
    with transaction.atomic():
        audit.record(
            "group.member_added", actor=staff["Adam"], target_id=finance.id, after={"user_id": staff["Huda"].id}
        )
        grown = {"grows": [{"kind": "group", "id": str(finance.id)}]}
        audit.record("access.self_granted", actor=staff["Adam"], target_id=staff["Adam"].id, after=grown, reason="x")
    return SimpleNamespace(
        web=web, finance=finance.id, twin=twin.id, grant=grant.id, type=old_type.id, mixed=mixed, request=asked
    )


def as_team(value):
    """The same definition with the new word."""
    if isinstance(value, list):
        return [as_team(each) for each in value]
    if isinstance(value, dict):
        return {key: "team" if (key, each) == ("kind", "group") else as_team(each) for key, each in value.items()}
    return value


def test_nothing_is_lost(desk, staff, filled, make_user):  # noqa: F811
    before = rows("SELECT id, updated_at FROM pz_org_audience_entry ORDER BY id")
    log = list(AuditEntry.objects.order_by("id").values())
    migrate()

    assert set(Team.objects.values_list("id", "name_en", "name_ar", "department")) == {
        (filled.finance, "Finance", "المالية", None),
        (filled.twin, "Finance", "المالية", None),
    }
    members = TeamMember.objects.values_list("team", "user", "is_lead")
    assert list(members) == [(filled.finance, staff["Huda"].id, False)], "and nobody leads anything"
    after = rows("SELECT id, updated_at FROM pz_org_audience_entry ORDER BY id")
    assert set(before) <= set(after), "unchanged, beside those that the one rule makes for the lists of a type"
    grant = Grant.objects.get(id=filled.grant)
    entries = set(grant.audience.entries.values_list("kind", "team", "user"))
    assert entries == {("team", filled.finance, None), ("person", None, desk.omar.id)}
    assert not AudienceEntry.objects.filter(kind="group").exists()

    type = RequestType.objects.get(id=filled.type)
    expected = as_team(filled.mixed)
    assert expected != filled.mixed
    assert type.draft == expected
    assert types.definition(type) == expected | {"targets": None}
    assert not types.has_unpublished_changes(type)
    readers = Grant.objects.filter(type=type.id, role__key="reader", revoked_at=None)
    lines = {(entry.kind, entry.team_id, entry.user_id) for each in readers for entry in each.audience.entries.all()}
    assert lines == {("team", filled.finance, None), ("person", None, desk.omar.id)}, "the list of viewers is a role"
    [assignment] = Assignment.objects.of(filled.request)
    assert assignment.sources == [
        {"kind": "team", "id": str(filled.finance), "instead_of": str(desk.sara.id)},
        {"kind": "role", "role": "department_manager"},
    ]
    for table, column in (("type", "draft"), ("type_version", "definition"), ("assignment", "sources")):
        assert rows(f"SELECT count(*) FROM pz_req_{table} WHERE {column}::text LIKE '%%\"group\"%%'") == [(0,)]
    kept = AuditEntry.objects.filter(id__in=[entry["id"] for entry in log]).order_by("id")
    assert list(kept.values()) == log, "the log is never changed, and the one rule only adds to it"


def test_a_published_version_is_protected_again(filled):
    migrate()
    with pytest.raises(DatabaseError, match="Guard G5"), transaction.atomic():
        TypeVersion.objects.update(number=9)


def test_everybody_has_the_access_they_had(desk, staff, filled, workspace):  # noqa: F811
    migrate()
    web = {"project": filled.web.id}
    assert {name: access.tier(user.id, filled.web.id) for name, user in {**staff, "Sara": desk.sara}.items()} == {
        "Huda": 5,
        "Lina": 0,
        "Adam": 0,
        "Sara": 0,
    }
    assert access.permissions(staff["Huda"].id, web) == {"project.read"}
    for user in (*staff.values(), desk.sara, desk.omar, desk.mona):
        managed = teams.which(user.id, teams.MANAGE)
        assert managed.count() == (2 if user == staff["Adam"] else 0)
        assert not teams.which(user.id, teams.CHOOSE_MEMBERS).difference(managed).exists()

    type = RequestType.objects.get(id=filled.type)
    first, second = types.definition(type)["chain"]["steps"]
    assert set(approvers.resolve(first, filled.request).people) == {staff["Lina"].id, staff["Huda"].id}
    assert set(approvers.resolve(second, filled.request).people) == {desk.mona.id, staff["Huda"].id}
    assert list(chain.missing([first, second])) == []
    finance, twin = Team.objects.get(id=filled.finance), Team.objects.get(id=filled.twin)
    assert sorted(use["kind"] for use in usage.uses_of(finance)) == ["grant", "grant", "request_type"], (
        "the viewers are a grant on the type"
    )
    assert usage.uses_of(twin) == []


def test_an_invitation_from_before_still_gives_the_team(staff, filled, make_user, rf):  # noqa: F811
    migrate()
    preset = Invitation.objects.get().preset
    assert preset == {
        "manager": None,
        "teams": [str(filled.finance)],
        "departments": [],
        "grants": [],
        "locale": "ar",
    }
    new = make_user("new@example.com")
    invitations.on_sign_in(new, False, rf.get("/"))
    assert Team.objects.filter(members__user=new).get().id == filled.finance
    assert access.tier(new.id, filled.web.id) == 5


def test_old_entries_of_the_log_stay_readable(staff, filled):  # noqa: F811
    migrate()
    adam = staff["Adam"]
    with changes.change(adam, "test") as ch:
        teams.add_member(ch, Team.objects.get(id=filled.finance), staff["Lina"])
    found = read.entries(adam, {"target": f"team:{filled.finance}"})
    assert [each["sentence"] for each in read.shown(adam, found, "en")] == [
        "Adam added Lina to the team Finance.",
        "Adam added Huda to the group Finance.",
    ]
    [gained] = read.shown(adam, read.entries(adam, {"action": "access.self_granted"}), "en")
    assert gained["after"] == [{"key": "grows", "label": i18n.t("audit.key.grows", "en"), "value": ["Group: Finance"]}]


def test_going_back_brings_the_groups_back(desk, filled):  # noqa: F811
    tables = {
        "pz_org_group": "id, name_en, name_ar",
        "pz_org_group_member": "id, group_id, user_id",
        "pz_org_audience_entry": "id, kind, group_id, user_id",
        "pz_org_invitation": "invite_id, preset",
        "pz_req_type": "id, draft, updated_at",
        "pz_req_type_version": "id, definition",
        "pz_req_assignment": "id, sources",
    }

    def everything():
        return {table: rows(f"SELECT {columns} FROM {table} ORDER BY 1") for table, columns in tables.items()}

    before = everything()
    migrate()
    migrate(OLD)
    after = everything()
    # The one rule makes audiences of its own on the way, and going back makes lists of them again.
    old_entries, entries = before.pop("pz_org_audience_entry"), after.pop("pz_org_audience_entry")
    assert set(old_entries) <= set(entries)
    assert after == before
