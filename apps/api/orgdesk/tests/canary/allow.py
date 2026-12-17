# SPDX-License-Identifier: AGPL-3.0-only

# Item key -> the people who may see it. Everybody else must see nothing of it.
ALLOW = {
    "item_a": {"member", "viewer"},
    "own_a": {"member"},
    "item_b": {"member_of_another_project"},
    "own_b": {"member_of_another_project"},
    "department_a": {"member", "org_admin_no_other_grant"},
    "department_b": {"member_of_another_project", "org_admin_no_other_grant"},
    # Not even its members.
    "group": {"org_admin_no_other_grant"},
}

_W = "api/workspaces/<str:slug>/"
_P = _W + "projects/<uuid:project_id>/"
_RELATIONS = (
    f"GET {_P}issues/<uuid:issue_id>/issue-relation/",
    f"GET {_P}issues/<uuid:pk>/",
    f"GET {_P}issues/list/",
    f"GET {_P}issues-detail/",
    f"GET {_W}work-items/<str:project_identifier>-<str:issue_identifier>/",
)
_ADD_RELATION = f"POST {_P}issues/<uuid:issue_id>/issue-relation/"
_PLANES_MEMBERSHIP = (
    "advance-analytics-charts/",
    "advance-analytics-stats/",
    "cycles/",
    "entity-search/",
    "issues/",
    "labels/",
    "modules/",
    "projects/",
    "projects/details/",
    "search/",
    "states/",
)

# (person, method and address) -> why this leak is known and what closes it.
# The sweep fails when one of these no longer leaks, so that the line is removed.
KNOWN = {
    **{
        (person, address): "TK-040: Plane shows the item at the other end of a relation to people who may not open it"
        for person in ("member", "viewer", "member_of_another_project")
        for address in (*_RELATIONS, *([] if person == "viewer" else [_ADD_RELATION]))
    },
    **{
        ("soft_deleted_member", f"GET {_W}{address}"): "TK-033: the projector switches such a membership off"
        for address in _PLANES_MEMBERSHIP
    },
}
