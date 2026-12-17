# SPDX-License-Identifier: AGPL-3.0-only

# Item key -> the people who may see it. Everybody else must see nothing of it.
ALLOW = {
    "item_a": {"member", "viewer"},
    "own_a": {"member"},
    "item_b": {"member_of_another_project"},
    "own_b": {"member_of_another_project"},
    # The queue of a department, as Plane would show it. Requests are read at our own addresses.
    "item_q": set(),
    "own_q": set(),
    "department_a": {"member", "org_admin_no_other_grant"},
    "department_b": {"member_of_another_project", "org_admin_no_other_grant"},
    # Not even its members.
    "group": {"org_admin_no_other_grant"},
}

# (person, method and address) -> the only fields of a closed project that this address is meant to show them, with the
# requirement that says so. Every other field there is still a leak.
NAMED_THERE = {
    # FR-04.8: an org admin knows the name of every project. Without it nobody could replace its last manager.
    ("org_admin_no_other_grant", "GET api/od/places/"): {"item_a: project name", "item_b: project name"},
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

# (person, method and address) -> why this leak is known and what closes it.
# The sweep fails when one of these no longer leaks, so that the line is removed.
KNOWN = {
    **{
        (person, address): "TK-040: Plane shows the item at the other end of a relation to people who may not open it"
        for person in ("member", "viewer", "member_of_another_project")
        for address in (*_RELATIONS, *([] if person == "viewer" else [_ADD_RELATION]))
    },
}
