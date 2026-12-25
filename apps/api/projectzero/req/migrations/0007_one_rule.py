# SPDX-License-Identifier: AGPL-3.0-only

"""The one access rule, all of it in one transaction.

It writes down what everybody can reach under the old rule, converts roles, the lists of request types and the places of
projects, and compares again with the code of the new rule. When anybody would gain anything, it raises, and nothing of
it is kept. The SQL and the keys are written here, so that later code cannot change what the old rule was.
"""

import sys
from collections import defaultdict

from django.db import migrations
from django.utils import timezone

REASON = "One access rule for every place"
RESOLVE = "dept.requests.resolve"

# What every active person can reach under the old rule, as rows of `projectzero.org.access.compare`.
OLD_RULE = """
WITH
people AS (SELECT id FROM users WHERE is_active AND NOT is_bot),
member_of AS (
    SELECT p.id AS user_id, e.audience_id FROM people p CROSS JOIN pz_org_audience_entry e WHERE e.kind = 'everyone'
    UNION
    SELECT e.user_id, e.audience_id FROM pz_org_audience_entry e JOIN people p ON p.id = e.user_id
    UNION
    SELECT m.user_id, e.audience_id FROM pz_org_audience_entry e
    JOIN pz_org_team_member m ON m.team_id = e.team_id JOIN people p ON p.id = m.user_id
    UNION
    SELECT m.user_id, e.audience_id FROM pz_org_audience_entry e
    JOIN pz_org_department_member m ON m.department_id = e.department_id JOIN people p ON p.id = m.user_id
),
live_projects AS (
    SELECT id FROM projects WHERE deleted_at IS NULL
    AND id NOT IN (SELECT queue_project_id FROM pz_org_department WHERE queue_project_id IS NOT NULL)
),
catalogue (key, place_type) AS (VALUES
    ('org.people.manage', 'organization'), ('org.groups.manage', 'organization'),
    ('org.departments.manage', 'organization'), ('org.roles.manage', 'organization'),
    ('org.access.manage', 'organization'), ('org.settings.manage', 'organization'),
    ('org.signin.manage', 'organization'), ('org.email.manage', 'organization'), ('org.ai.manage', 'organization'),
    ('org.audit.read', 'organization'), ('org.overview.read', 'organization'),
    ('org.requests.read_shared', 'organization'), ('org.emergency.use', 'organization'),
    ('org.jobs.read', 'organization'), ('org.project.create', 'organization'), ('org.clients.manage', 'organization'),
    ('org.meetings.manage', 'organization'),
    ('dept.settings.manage', 'department'), ('dept.members.manage', 'department'),
    ('dept.types.manage', 'department'), ('dept.access.grant', 'department'),
    ('dept.requests.read_all', 'department'), ('dept.requests.assign', 'department'),
    ('dept.requests.resolve', 'department'), ('dept.requests.submit_for', 'department'),
    ('dept.requests.share', 'department'),
    ('project.read', 'project'), ('project.items.write', 'project'), ('project.manage', 'project'),
    ('project.access.grant', 'project'), ('project.fields.manage', 'project'),
    ('project.automation.manage', 'project'), ('project.import', 'project'), ('project.baseline.manage', 'project'),
    ('project.reports.create', 'project'), ('project.time.log', 'project'), ('project.time.manage', 'project'),
    ('project.money.read', 'project'), ('project.money.manage', 'project')
),
grants AS (
    SELECT g.id, g.role_id, g.audience_id, g.place_type, g.department_id, g.project_id, r.key AS role_key,
        r.permissions, r.tier
    FROM pz_org_grant g JOIN pz_org_role r ON r.id = g.role_id
    WHERE g.revoked_at IS NULL AND (g.project_id IS NULL OR g.project_id IN (SELECT id FROM live_projects))
),
held AS (
    SELECT DISTINCT m.user_id, g.place_type, COALESCE(g.department_id, g.project_id) AS place_id, c.key
    FROM grants g
    JOIN member_of m ON m.audience_id = g.audience_id
    JOIN catalogue c ON c.key = ANY (g.permissions) AND c.place_type = g.place_type
),
tiers AS (
    SELECT m.user_id, g.project_id, MAX(g.tier) AS tier
    FROM grants g JOIN member_of m ON m.audience_id = g.audience_id
    WHERE g.place_type = 'project'
    GROUP BY m.user_id, g.project_id
),
sent AS (SELECT * FROM pz_req_request WHERE submitted_at IS NOT NULL),
opens AS (
    SELECT p.id AS user_id, r.issue_id FROM pz_req_request r
    JOIN people p ON p.id IN (r.requester_id, r.submitted_by_id)
    UNION
    SELECT a.approver_id, r.issue_id FROM sent r
    JOIN pz_req_assignment a ON a.request_id = r.issue_id
    JOIN pz_req_step s ON s.id = a.step_id
    JOIN people p ON p.id = a.approver_id
    WHERE s.activated_at IS NOT NULL AND a.state IN ('waiting', 'decided', 'superseded')
    UNION
    SELECT m.user_id, r.issue_id FROM sent r
    JOIN pz_req_type t ON t.id = r.type_id
    JOIN member_of m ON m.audience_id = t.resolver_audience_id
    JOIN held h ON h.user_id = m.user_id AND h.place_type = 'department' AND h.place_id = r.department_id
        AND h.key = 'dept.requests.resolve'
    WHERE r.opened_at IS NOT NULL
    UNION
    SELECT m.user_id, r.issue_id FROM sent r
    JOIN pz_req_type t ON t.id = r.type_id
    JOIN member_of m ON m.audience_id = t.viewer_audience_id
    UNION
    SELECT h.user_id, r.issue_id FROM sent r
    JOIN held h ON h.place_type = 'department' AND h.place_id = r.department_id AND h.key = 'dept.requests.read_all'
    UNION
    SELECT h.user_id, r.issue_id FROM sent r
    JOIN held h ON h.place_type = 'organization' AND h.key = 'org.requests.read_shared'
    WHERE r.admins_can_read OR r.shared_with_admins_at IS NOT NULL
    UNION
    SELECT x.user_id, r.issue_id FROM sent r
    JOIN pz_org_item_access x ON x.issue_id = r.issue_id AND x.expires_at > clock_timestamp()
    JOIN held h ON h.user_id = x.user_id AND h.place_type = 'organization' AND h.key = 'org.emergency.use'
)
SELECT t.user_id, 'project', t.project_id::text, LEAST(t.tier, pm.role)::text
FROM tiers t
JOIN project_members pm ON pm.project_id = t.project_id AND pm.member_id = t.user_id
    AND pm.is_active AND pm.deleted_at IS NULL
WHERE t.tier > 0
UNION
SELECT user_id, 'request', issue_id::text, NULL FROM opens
UNION
SELECT m.user_id, 'resolves', t.id::text, t.department_id::text
FROM pz_req_type t
JOIN member_of m ON m.audience_id = t.resolver_audience_id
JOIN held h ON h.user_id = m.user_id AND h.place_type = 'department' AND h.place_id = t.department_id
    AND h.key = 'dept.requests.resolve'
UNION
SELECT m.user_id, 'requests_to', t.id::text, NULL
FROM pz_req_type t JOIN member_of m ON m.audience_id = t.requester_audience_id
UNION
SELECT user_id, 'permission',
    CASE WHEN place_type = 'organization' THEN 'organization' ELSE place_type || ':' || place_id END, key
FROM held
UNION
SELECT m.user_id, 'manages', g.department_id::text, NULL
FROM grants g JOIN member_of m ON m.audience_id = g.audience_id
WHERE g.role_key = 'department_manager' AND g.department_id IS NOT NULL
UNION
SELECT m.user_id, 'field', f.id::text, NULL
FROM pz_items_field f
JOIN pz_items_field_role fr ON fr.field_id = f.id AND (fr.can_view OR fr.can_edit)
JOIN grants g ON g.role_id = fr.role_id AND (
    (f.scope_type = 'project' AND g.place_type = 'project' AND g.project_id = f.project_id)
    OR (f.scope_type = 'department' AND g.place_type = 'department' AND g.department_id = f.department_id)
)
JOIN member_of m ON m.audience_id = g.audience_id
WHERE EXISTS (SELECT 1 FROM pz_items_field_role v WHERE v.field_id = f.id AND v.can_view)
"""

ORG_KEYS = [
    "org.people.manage",
    "org.groups.manage",
    "org.departments.manage",
    "org.roles.manage",
    "org.access.manage",
    "org.settings.manage",
    "org.signin.manage",
    "org.email.manage",
    "org.ai.manage",
    "org.audit.read",
    "org.overview.read",
    "org.requests.read_shared",
    "org.emergency.use",
    "org.jobs.read",
    "org.project.create",
    "org.clients.manage",
    "org.meetings.manage",
]
OLD_DEPARTMENT_KEYS = [
    "dept.settings.manage",
    "dept.members.manage",
    "dept.types.manage",
    "dept.access.grant",
    "dept.requests.read_all",
    "dept.requests.assign",
    RESOLVE,
    "dept.requests.submit_for",
    "dept.requests.share",
]
OLD_PROJECT_KEYS = [
    "project.read",
    "project.items.write",
    "project.manage",
    "project.access.grant",
    "project.fields.manage",
    "project.automation.manage",
    "project.import",
    "project.baseline.manage",
    "project.reports.create",
    "project.time.log",
    "project.time.manage",
    "project.money.read",
    "project.money.manage",
]
# The kind of place of each key of the old catalogue. A key counted only in grants on its own kind.
OLD_PLACE = {
    **dict.fromkeys(ORG_KEYS, "organization"),
    **dict.fromkeys(OLD_DEPARTMENT_KEYS, "department"),
    **dict.fromkeys(OLD_PROJECT_KEYS, "project"),
}
READER = ["type.requests.read", "project.read"]
EDITOR = ["project.read", "project.items.write", "project.time.log"]
MAINTAINER = [
    *EDITOR,
    "dept.structure.manage",
    "project.manage",
    "project.fields.manage",
    "project.import",
    "project.baseline.manage",
    "project.reports.create",
]
MANAGER = sorted(
    {*OLD_DEPARTMENT_KEYS, "dept.structure.manage", "type.requests.read", *OLD_PROJECT_KEYS, "project.delete"}
)
BUILT_IN = {
    "requester": (["type.request"], "Requester", "مقدّم طلب"),
    "reader": (READER, "Reader", "قارئ"),
    "editor": (EDITOR, "Editor", "محرّر"),
    "resolver": ([RESOLVE], "Resolver", "منفّذ"),
    "maintainer": (MAINTAINER, "Maintainer", "منظِّم"),
    "manager": (MANAGER, "Manager", "مدير"),
    "admin": (ORG_KEYS, "Admin", "مسؤول"),
}
# Old built-in role -> new one. Grants of Project manager move to Manager, which holds its keys.
RENAMED = {
    "org_admin": "admin",
    "department_manager": "manager",
    "resolver": "resolver",
    "member": "editor",
    "viewer": "reader",
}
MERGED = {"project_manager": "manager"}
# The old roles, for the way back: place type, level, keys and names.
OLD_ROLES = {
    "org_admin": ("organization", None, ORG_KEYS, "Org admin", "مسؤول المؤسسة"),
    "department_manager": ("department", None, OLD_DEPARTMENT_KEYS, "Department manager", "مدير القسم"),
    "resolver": ("department", None, [RESOLVE], "Resolver", "منفّذ"),
    "project_manager": ("project", 20, OLD_PROJECT_KEYS, "Project manager", "مدير المشروع"),
    "member": ("project", 15, EDITOR, "Member", "عضو"),
    "viewer": ("project", 5, ["project.read"], "Viewer", "مشاهد"),
}
TIERS = {"project.read": 5, "project.items.write": 15, "project.manage": 20, "project.delete": 20}
TIERS["project.access.grant"] = 20

# Audience -> the IDs of everyone in it, active or not: a person who comes back has what they had.
MEMBERS = """
SELECT e.audience_id, e.id, u.id FROM pz_org_audience_entry e
JOIN users u ON NOT u.is_bot AND (
    e.kind = 'everyone' OR u.id = e.user_id
    OR u.id IN (SELECT user_id FROM pz_org_team_member WHERE team_id = e.team_id)
    OR u.id IN (SELECT user_id FROM pz_org_department_member WHERE department_id = e.department_id)
)
"""


def tier_of(keys):
    """As `permissions.tier_of`: the highest level a project key needs, 5 for one that needs none."""
    return max((TIERS.get(key, 5) for key in keys if key.startswith("project.")), default=None)


class Gained(Exception):
    pass


# The code of today asks which accounts belong to programs. At this point there are none, and their table comes later.
NO_SERVICE_ACCOUNTS = """
CREATE TEMPORARY TABLE pz_org_service_account (user_id uuid, responsible_id uuid, deleted_at timestamptz)
"""


def forward(apps, schema_editor):
    m = _Models(apps)
    if not m.Role.objects.exists():
        return  # an empty database: the roles are written after the migrations
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(NO_SERVICE_ACCOUNTS)
        cursor.execute("DELETE FROM pz_org_access_snapshot")
        cursor.execute(f"INSERT INTO pz_org_access_snapshot (user_id, kind, target_id, level) {OLD_RULE}")
    members = _members(schema_editor)
    eligible = _eligible(m, members)
    roles = _builtin_roles(m)
    _custom_roles(m)
    _lists(m, roles, members, eligible)
    _placed_projects(m, roles, members)
    _defaults(m, roles)
    _compare()
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("DROP TABLE pg_temp.pz_org_service_account")


class _Models:
    def __init__(self, apps):
        for app, name in (
            ("pz_org", "Role"),
            ("pz_org", "Grant"),
            ("pz_org", "Audience"),
            ("pz_org", "AudienceEntry"),
            ("pz_org", "Department"),
            ("pz_org", "DepartmentMember"),
            ("pz_org", "ProjectPlace"),
            ("pz_items", "FieldRole"),
            ("pz_req", "RequestType"),
        ):
            setattr(self, name, apps.get_model(app, name))


def _members(schema_editor):
    """(audience -> IDs, entry of an audience -> IDs), of everyone, active or not."""
    by_audience, by_entry = defaultdict(set), defaultdict(set)
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(MEMBERS)
        for audience_id, entry_id, user_id in cursor.fetchall():
            by_audience[audience_id].add(user_id)
            by_entry[entry_id].add(user_id)
    return by_audience, by_entry


def _eligible(m, members):
    """Department -> who held `dept.requests.resolve` there under the old rule, before custom roles lose the key."""
    found = defaultdict(set)
    grants = m.Grant.objects.filter(revoked_at=None, place_type="department", role__place_type="department")
    for grant in grants.filter(role__permissions__contains=[RESOLVE]):
        found[grant.department_id] |= members[0][grant.audience_id]
    return found


def _builtin_roles(m):
    """Step 2. Returns the new built-in roles by key."""
    old = {role.key: role for role in m.Role.objects.filter(is_builtin=True)}
    for key, new in RENAMED.items():
        if key in old:
            m.Role.objects.filter(pk=old[key].pk).update(key=new)
    found = {}
    for key, (keys, name_en, name_ar) in BUILT_IN.items():
        values = {"permissions": sorted(keys), "tier": tier_of(keys), "place_type": None}
        values |= {"name_en": name_en, "name_ar": name_ar, "is_builtin": True}
        found[key], _ = m.Role.objects.update_or_create(key=key, defaults=values)
    for key, into in MERGED.items():
        if key not in old:
            continue
        merged, target = old[key], found[into]
        m.Grant.objects.filter(role=merged).update(role=target)
        for row in m.FieldRole.objects.filter(role=merged):
            same = m.FieldRole.objects.filter(field=row.field_id, role=target).first()
            if same:
                same.can_view, same.can_edit = same.can_view or row.can_view, same.can_edit or row.can_edit
                same.save(update_fields=["can_view", "can_edit"])
                row.delete()
            else:
                m.FieldRole.objects.filter(pk=row.pk).update(role=target)
        merged.delete()
    return found


def _custom_roles(m):
    """Step 3. A key counted only in grants on its own kind of place, so the others go. `dept.requests.resolve` goes
    too: it made a person eligible, and would open every open request below the grant now."""
    for role in m.Role.objects.filter(is_builtin=False):
        keys = sorted(key for key in role.permissions if OLD_PLACE.get(key) == role.place_type and key != RESOLVE)
        m.Role.objects.filter(pk=role.pk).update(permissions=keys, tier=tier_of(keys), place_type=None)


def _lists(m, roles, members, eligible):
    """Step 5. Each line of a list becomes a grant on the type."""
    by_entry = members[1]
    for type in m.RequestType.objects.all():
        for column, role in (("requester_audience_id", "requester"), ("viewer_audience_id", "reader")):
            for entry in m.AudienceEntry.objects.filter(audience=getattr(type, column)):
                _give(m, roles[role], [_row(entry)], {"type": type})
        held = eligible[type.department_id]
        for entry in m.AudienceEntry.objects.filter(audience=type.resolver_audience_id):
            everybody = by_entry[entry.id]
            if everybody and everybody <= held:
                _give(m, roles["resolver"], [_row(entry)], {"type": type})
                continue
            for user_id in sorted(everybody & held, key=str):
                _give(m, roles["resolver"], [{"kind": "person", "user_id": user_id}], {"type": type})
    for grant in m.Grant.objects.filter(role=roles["resolver"], place_type="department", revoked_at=None):
        _revoke(grant)


def _placed_projects(m, roles, members):
    """Step 6. A project put into a department would open to whoever holds a role there. Where anybody would gain a
    level, or a field that is limited to a role, it goes back among the shared projects."""
    by_audience = members[0]
    for place in m.ProjectPlace.objects.exclude(department=None).select_related("project"):
        on_it = defaultdict(lambda: (0, set()))
        for grant in m.Grant.objects.filter(revoked_at=None, project=place.project_id).select_related("role"):
            for user_id in by_audience[grant.audience_id]:
                tier, held = on_it[user_id]
                on_it[user_id] = max(tier, grant.role.tier or 0), held | {grant.role_id}
        above = m.Grant.objects.filter(revoked_at=None, department=place.department_id)
        if place.folder_id:
            above |= m.Grant.objects.filter(revoked_at=None, folder=place.folder_id)
        reached = [(by_audience[grant.audience_id], grant.role) for grant in above.select_related("role")]
        in_department = m.DepartmentMember.objects.filter(department=place.department_id)
        reached.append((set(in_department.values_list("user_id", flat=True)), roles["reader"]))
        limited = set(
            m.FieldRole.objects.filter(field__project=place.project_id).values_list("role_id", flat=True)
        )
        gaining = {
            user_id
            for users, role in reached
            for user_id in users
            if (role.tier or 0) > on_it[user_id][0] or role.pk in limited and role.pk not in on_it[user_id][1]
        }
        if gaining:
            _unplace(m, place, len(gaining))


def _unplace(m, place, count):
    from projectzero.core import audit
    from projectzero.org import placement

    before = {"department": str(place.department_id), "folder": place.folder_id and str(place.folder_id)}
    m.ProjectPlace.objects.filter(pk=place.pk).update(department=None, folder=None, sort_order=0)
    project = place.project
    audit.record(
        "project.moved",
        actor=None,
        target_id=project.id,
        target_ref=project.identifier,
        project_id=project.id,
        reason=REASON,
        before=before,
        after={"department": None, "folder": None},
    )
    placement.tell_moved_back(project.id, place.department_id, count)


def _defaults(m, roles):
    """Step 7. Every department: its members, Reader, the department."""
    for department in m.Department.objects.all():
        audience = _make(m, [{"kind": "department", "department_id": department.pk}])
        same = m.Grant.objects.filter(audience=audience, department=department, place_type="department")
        if not same.filter(revoked_at=None, role=roles["reader"]).exists():
            _give(m, roles["reader"], [{"kind": "department", "department_id": department.pk}], {"department": department})


def _compare():
    """Step 8, with the code of the new rule."""
    from projectzero.core import audit
    from projectzero.org.access import compare

    found = compare.differences(compare.stored(), compare.after(), compare.below)
    if found.gains:
        raise Gained(compare.told(found.gains))
    lost, what = defaultdict(list), compare.labels(found.losses)
    for row in found.losses:
        lost[row.user_id].append(what[row])
    for user_id, rows in lost.items():
        audit.record("access.rule_changed", actor=None, target_id=user_id, reason=REASON, before={"lost": rows})
    if lost:
        sys.stdout.write(f"\n  One access rule: {len(found.losses)} rows lost, no row gained.\n")
        sys.stdout.write(compare.told(found.losses))


def _row(entry):
    return {
        "kind": entry.kind,
        **{column: getattr(entry, column) for column in ("user_id", "team_id", "department_id") if getattr(entry, column)},
    }


def _make(m, rows):
    """As `audience.make`: the audience with exactly these entries."""
    wanted = {_key(row): row for row in rows}
    for audience in m.Audience.objects.filter(entries__kind=rows[0]["kind"]).distinct():
        if {_key(_row(entry)) for entry in m.AudienceEntry.objects.filter(audience=audience)} == wanted.keys():
            return audience
    audience = m.Audience.objects.create()
    m.AudienceEntry.objects.bulk_create([m.AudienceEntry(audience=audience, **row) for row in wanted.values()])
    return audience


def _key(row):
    return tuple(sorted((key, str(value)) for key, value in row.items()))


def _give(m, role, rows, place):
    _grant(m, role, _make(m, rows), place)


def _grant(m, role, audience, place):
    [(kind, thing)] = place.items()
    values = {"role": role, "audience": audience, "place_type": kind, "revoked_at": None, kind: thing}
    if not m.Grant.objects.filter(**values).exists():
        m.Grant.objects.create(**values)


def _revoke(grant):
    from projectzero.core import audit

    type(grant).objects.filter(pk=grant.pk).update(revoked_at=timezone.now())
    details = {
        "role_id": grant.role_id,
        "audience_id": grant.audience_id,
        "place": {"department": grant.department_id},
        "permissions": grant.role.permissions,
    }
    audit.record(
        "grant.revoked", actor=None, target_id=grant.pk, department_id=grant.department_id, reason=REASON, before=details
    )


def backward(apps, schema_editor):
    """Back to the old rule, never to more than the new one gives: what it cannot hold is taken away."""
    m = _Models(apps)
    if not m.Role.objects.exists():
        return
    roles = {role.key: role for role in m.Role.objects.filter(is_builtin=True)}
    lists = {"requester": "requester_audience", "reader": "viewer_audience", "resolver": "resolver_audience"}
    for type in m.RequestType.objects.all():
        rows = defaultdict(list)
        for grant in m.Grant.objects.filter(type=type, revoked_at=None).select_related("role"):
            if grant.role.key in lists:
                rows[grant.role.key] += [_row(entry) for entry in m.AudienceEntry.objects.filter(audience=grant.audience)]
            if grant.role.key == "resolver":  # the old rule asked for both
                _grant(m, grant.role, grant.audience, {"department": type.department})
        for key, column in lists.items():
            setattr(type, column, _make(m, rows[key]) if rows[key] else None)
        type.save(update_fields=list(lists.values()))
    m.Grant.objects.filter(place_type__in=("folder", "type")).delete()
    on_projects = {"editor", "reader", "manager", "maintainer"}
    m.Grant.objects.filter(role__key__in=on_projects - {"manager"}).exclude(place_type="project").delete()
    m.Grant.objects.filter(role__key__in=("requester",)).delete()
    m.Grant.objects.filter(role__key="manager", place_type="organization").delete()

    project_manager = m.Role.objects.create(key="project_manager", **_old("project_manager"))
    if "manager" in roles:
        m.Grant.objects.filter(role=roles["manager"], place_type="project").update(role=project_manager)
        to_projects = m.FieldRole.objects.filter(role=roles["manager"], field__scope_type="project")
        to_projects.update(role=project_manager)
    for old, new in RENAMED.items():
        if new in roles:
            m.Role.objects.filter(pk=roles[new].pk).update(key=old, **_old(old))
    for key, place_type in (("requester", "department"), ("maintainer", "project")):
        if key in roles:
            keys = [key for key in BUILT_IN[key][0] if OLD_PLACE.get(key) == place_type]
            tier = 20 if place_type == "project" else None
            values = {"key": None, "is_builtin": False, "place_type": place_type, "permissions": keys, "tier": tier}
            m.Role.objects.filter(pk=roles[key].pk).update(**values)
    for role in m.Role.objects.filter(is_builtin=False, place_type=None):
        kinds = {OLD_PLACE[key] for key in role.permissions if key in OLD_PLACE}
        place_type = next((kind for kind in ("project", "department", "organization") if kind in kinds), "department")
        keys = sorted(key for key in role.permissions if OLD_PLACE.get(key) == place_type)
        tier = (tier_of(keys) or 5) if place_type == "project" else None
        m.Role.objects.filter(pk=role.pk).update(place_type=place_type, permissions=keys, tier=tier)


def _old(key):
    place_type, tier, keys, name_en, name_ar = OLD_ROLES[key]
    values = {"place_type": place_type, "tier": tier, "permissions": sorted(keys), "is_builtin": True}
    return values | {"name_en": name_en, "name_ar": name_ar}


class Migration(migrations.Migration):
    """Data only. The schema around it: `pz_org`'s `one_rule_tables` before, `role_place_type_gone` and
    `type_lists_gone` after."""

    dependencies = [
        ("pz_req", "0006_teams"),
        ("pz_org", "0013_one_rule_tables"),
        ("pz_items", "0008_formulas"),
        ("pz_core", "0007_working_calendar"),
    ]
    operations = [migrations.RunPython(forward, backward)]
