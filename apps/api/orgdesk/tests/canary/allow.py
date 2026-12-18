# SPDX-License-Identifier: AGPL-3.0-only

_MANAGERS = {"department_manager", "manager_who_approves"}
# Item key -> the people who may see it. Everybody else must see nothing of it.
ALLOW = {
    # A role on a department holds in everything in it (design 6.1).
    "item_a": {"member", "viewer", "member_of_both_projects", "project_manager", "manager_of_department_a"},
    "own_a": {"member"},
    "item_b": {"member_of_another_project", "member_of_both_projects"},
    "own_b": {"member_of_another_project"},
    # The queue of a department, as Plane would show it. Requests are read at our own addresses.
    "item_q": set(),
    "own_q": set(),
    # A request type is read where it is managed and where it is sent. What is not published yet stays where it is
    # managed. A request shows the form that it was written in.
    "type_published": {"requester", "resolver", *_MANAGERS},
    "type_with_steps": {"requester", "resolver", "approver", *_MANAGERS},
    "type_draft": _MANAGERS,
    "request_open": {"requester", "resolver", *_MANAGERS},
    "request_draft": {"requester"},
    # It waits at its first step. Whoever decides later does not know of it yet, and neither does the resolver.
    "request_waiting": {"requester", "approver", *_MANAGERS},
    "request_by_resolver": {"resolver", *_MANAGERS},
    # Notes are for those who do the work, unless they asked for it or decide about it, now or at a later step.
    "private_note": {"resolver", *_MANAGERS},
    "note_on_request_by_resolver": _MANAGERS,
    "note_on_request_waiting": {"department_manager"},
    # A custom field: its name, and its value on an item.
    "field_open": {"member", "viewer", "member_of_both_projects", "project_manager", "manager_of_department_a"},
    "field_limited": {"project_manager", "manager_of_department_a"},
    "field_department": {"resolver", "resolver_of_another_type", *_MANAGERS},
    "department_a": {"member", "org_admin_no_other_grant", "manager_of_department_a"},
    "department_b": {"member_of_another_project", "org_admin_no_other_grant"},
    # A department's home page is read by whoever finds the department in the tree (FR-39.1). Its pins are pages,
    # which keep their own markers and are shown only to who may open them.
    "home_a": {
        "member",
        "viewer",
        "member_of_both_projects",
        "project_manager",
        "org_admin_no_other_grant",
        "manager_of_department_a",
    },
    "home_b": {"member_of_another_project", "member_of_both_projects", "org_admin_no_other_grant"},
    # A folder is found by who may open something in it or add something to it.
    "folder_a": {"member", "viewer", "member_of_both_projects", "project_manager", "manager_of_department_a"},
    "folder_b": {"member_of_another_project", "member_of_both_projects"},
    "folder_q": {"resolver", *_MANAGERS},
    # Who is in a team sees it.
    "team_a": {"member", "org_admin_no_other_grant", "manager_of_department_a"},
    "team_b": {"member_of_another_project", "org_admin_no_other_grant"},
    "invitation": {"org_admin_no_other_grant"},
    "invitation_secret": set(),
    # A dashboard is seen by its owner and by whoever it is shared with, and gives nobody access to anything.
    "dashboard_private": {"member"},
    "dashboard_shared": {"member", "member_of_another_project"},
    # A template is seen by its owner, by whoever it is shared with and by the readers of a project it is shared with.
    # Its draft is for its owner and for whoever manages a place it is shared with.
    "template_private": {"member"},
    "template_private_draft": {"member"},
    "template_shared": {"member", "member_of_another_project"},
    "template_shared_draft": {"member"},
    "template_in_project": {
        "member",
        "viewer",
        "member_of_both_projects",
        "project_manager",
        "manager_of_department_a",
    },
    "template_in_project_draft": {"member", "project_manager", "manager_of_department_a"},
    # A run and its rows are its creator's alone (FR-24.52).
    "template_run": {"member"},
    # A schedule is its owner's and the managers' of its project (design 11.14, "Rights").
    "template_schedule": {"member", "project_manager", "manager_of_department_a"},
    # The name of the template an item was made from: who may see the template and open the item.
    "made_from": {"member"},
}

_ALL_TEAMS = {"department_a: department", "department_b: department", "team_a: team", "team_b: team"}
# (person, method and address) -> the only closed fields that this address is meant to show them, with the
# requirement that says so. Every other field there is still a leak.
NAMED_THERE = {
    # FR-04.8: an org admin knows the name of every project. Without it nobody could replace its last manager.
    ("org_admin_no_other_grant", "GET api/od/places/"): {"item_a: project name", "item_b: project name"},
    ("org_admin_no_other_grant", "GET api/od/overview/"): {"item_a: project name", "item_b: project name"},
    # Design 11.12: a booked meeting may be sent to any project the person may name, as `GET api/od/places/` shows them.
    ("org_admin_no_other_grant", "GET api/od/settings/meetings/calendly/event-types/"): {
        "item_a: project name",
        "item_b: project name",
    },
    # FR-04.5: who decides about access to a project knows the teams that have it or get it.
    # FR-04.5 and FR-03.1: the places above a project are named with the roles that come from them, as in the tree.
    ("project_manager", "GET api/od/grants/"): {"team_a: team", "department_a: department"},
    ("project_manager", "POST api/od/grants/"): {"team_a: team", "team_b: team"},
    # The same for who decides about access to it from its department (design 6.1), who knows the first already.
    ("manager_of_department_a", "POST api/od/grants/"): {"team_b: team"},
    ("project_manager", "GET api/od/access/explain/"): {"team_a: team"},
    ("project_manager", "GET api/workspaces/<str:slug>/projects/<uuid:project_id>/members/"): {"team_a: team"},
    # FR-03.5: who decides about access or request types anywhere chooses among all teams and departments.
    ("project_manager", "GET api/od/audience-options/"): _ALL_TEAMS,
    ("department_manager", "GET api/od/audience-options/"): _ALL_TEAMS,
    ("manager_who_approves", "GET api/od/audience-options/"): _ALL_TEAMS,
    ("manager_of_another_department", "GET api/od/audience-options/"): _ALL_TEAMS,
    ("manager_of_department_a", "GET api/od/audience-options/"): _ALL_TEAMS
    - {"department_a: department", "team_a: team"},
    # FR-03.1: whoever may open a project finds it in its department.
    ("viewer", "GET api/od/tree/"): {"department_a: department"},
    ("project_manager", "GET api/od/tree/"): {"department_a: department"},
    ("member_of_both_projects", "GET api/od/tree/"): {"department_a: department", "department_b: department"},
    # FR-39.1: the home page of a department is found where the department is, and says which department it is.
    ("viewer", "GET api/od/departments/<uuid:department_id>/home/"): {"department_a: department"},
    ("project_manager", "GET api/od/departments/<uuid:department_id>/home/"): {"department_a: department"},
    ("member_of_both_projects", "GET api/od/departments/<uuid:department_id>/home/"): {
        "department_a: department",
        "department_b: department",
    },
    # FR-04.11: one item and what belongs to it. Nothing else of its project, not even its name.
    ("emergency_access", "GET api/od/items/<str:number>/"): {
        "item_a: item",
        "item_a: item, description",
        "item_a: state",
        "item_a: state, Arabic name",
        "item_a: label",
        "item_a: label, Arabic name",
        "item_a: comment",
        "item_a: link title",
        "item_a: link address",
        "item_a: file name",
        "item_a: file address",
        "item_a: history",
        # Its custom field values, each with the field's name. Not the field that is limited to some roles.
        "field_open: custom field, name_en",
        "field_open: custom field, name_ar",
        "field_open: custom field, help_en",
        "field_open: custom field, help_ar",
        "field_open: custom field, value",
        # Its Meeting.
        "item_a: meeting_place",
        "item_a: meeting_link",
        "item_a: meeting_reason",
        "item_a: meeting_person, host",
        "item_a: meeting_person, name",
        "item_a: meeting_person, address",
        "item_a: meeting_person, answer",
    },
}

# (person, method and address) -> why this leak is known and what closes it.
# The sweep fails when one of these no longer leaks, so that the line is removed.
KNOWN = {}
