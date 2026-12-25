# SPDX-License-Identifier: AGPL-3.0-only

"""Work items and projects."""

from projectzero.ai.spelling import same_spelling
from projectzero.mcp.calls import Stop, may
from projectzero.mcp.names import comment_of, local
from projectzero.mcp.tools.kinds import (
    DAY_OR_NOTHING,
    NAMES,
    PAGE,
    WORDS,
    WORDS_OR_NOTHING,
    YES_OR_NO,
    handles,
    keep_the_rest,
    listed,
    more,
    page_of,
    part_of,
    refuse_unknown,
)
from projectzero.mcp.writing import to_html, to_markdown

ITEMS = "projects/<uuid:project_id>/work-items"
ITEM = "projects/<uuid:project_id>/work-items/<uuid:pk>"
BY_CODE = "work-items/<str:project_identifier>-<str:issue_identifier>"
PROJECT = "projects/<uuid:pk>"
GROUPS = ("backlog", "unstarted", "started", "completed", "cancelled")
PRIORITY = {"type": "string", "enum": ["urgent", "high", "medium", "low", "none"]}
COMMENTS = 20
# What a work item has besides its title and text, as the tools call it.
FIELDS = {
    "status": WORDS,
    "priority": PRIORITY,
    "assignees": NAMES,
    "labels": NAMES,
    "start": DAY_OR_NOTHING,
    "due": DAY_OR_NOTHING,
    "parent": WORDS_OR_NOTHING,
    "cycle": WORDS_OR_NOTHING,
    "modules": NAMES,
    "estimate_minutes": {"type": ["integer", "null"], "minimum": 0},
}
RELATIONS = {
    "blocked_by": "blocked by",
    "blocking": "blocks",
    "duplicate": "duplicate of",
    "relates_to": "relates to",
    "start_after": "starts after",
    "start_before": "starts before",
    "finish_after": "finishes after",
    "finish_before": "finishes before",
}


# Finding


@handles(
    "find",
    "work_item",
    "in = project; status = its name, a group or open; person = who does it; from, to = due",
    f"GET {ITEMS}",
)
def find_items(names, given):
    everywhere = not given.get("in") and may("GET", "work-items")
    project = None if everywhere else names.project_or_only(given.get("in"))
    query = {
        "per_page": PAGE,
        "cursor": f"{PAGE}:{page_of(given) - 1}:0",
        "order_by": "-updated_at",
        "name": given.get("text"),
        "target_date": _between(given),
        **_status(names, given.get("status"), project),
    }
    if who := given.get("person"):
        query["assignees"] = names.person(who, project and project["id"])
    found = names.calls.get(f"projects/{project['id']}/work-items" if project else "work-items", **query)
    return {
        "content": [short(names, row, with_project=everywhere) for row in found["results"]],
        "total": found["total_count"],
        "page": page_of(given),
        "next": more("find", given, found["next_page_results"]),
    }


def _between(given):
    ends = [(given.get("from"), "after"), (given.get("to"), "before")]
    return ",".join(f"{day};{word}" for day, word in ends if day)


def _status(names, wanted, project):
    if not wanted:
        return {}
    word = wanted.strip().lower()
    if word == "open":
        return {"state_group": ",".join(GROUPS[:3])}
    if word in GROUPS:
        return {"state_group": word}
    if project:
        return {"state": names.state(wanted, project["id"])}
    # Each project has its own, often with the same names.
    rows = names.get("states")
    one = names.pick("status", wanted, _one_of_each(rows), lambda row: (row["name"], row.get("name_ar")))
    return {"state": ",".join(str(row["id"]) for row in rows if row["name"] == one["name"])}


def _one_of_each(rows):
    return list({row["name"]: row for row in rows}.values())


def ref_of(names, row):
    return f"{names.code_of(row['project_id'])}-{row['sequence_id']}"


def short(names, row, with_project=False):
    """A work item in a list."""
    project_id = row["project_id"]
    priority = row["priority"]
    return {
        "ref": ref_of(names, row),
        "title": row["name"],
        "status": names.state_name(row["state_id"], project_id),
        "priority": None if priority == "none" else priority,
        "assignees": names.called(row["assignee_ids"], project_id),
        "start": row.get("start_date"),
        "due": row.get("target_date"),
        "project": next((one["name"] for one in names.projects if one["id"] == str(project_id)), None)
        if with_project
        else None,
    }


@handles("find", "project", "text = part of its name", f"GET {PROJECT}")
def find_projects(names, given):
    found = _with_text(names.projects, given.get("text"))
    start = (page_of(given) - 1) * PAGE
    return {
        "content": [{"ref": row["code"], "name": row["name"]} for row in found[start : start + PAGE]],
        "total": len(found),
        "next": more("find", given, len(found) > start + PAGE),
    }


def _with_text(rows, text):
    word = same_spelling(text or "")
    return [row for row in rows if word in same_spelling(row["name"]) or word == row["code"].lower()]


# Reading


@handles("read", "work_item", "with its text, fields, comments and what hangs on it", f"GET {BY_CODE}")
def read_item(names, given):
    row = names.item(given["ref"])
    project_id, base = row["project_id"], f"projects/{row['project_id']}/work-items/{row['id']}"
    text, has_more = part_of(to_markdown(row["description_html"], names.people(project_id)), given)
    if page_of(given) > 1:
        return {"content": {"ref": ref_of(names, row), "text": text}, "next": more("read", given, has_more)}
    labels = {str(each["id"]): each["name"] for each in names.get(f"projects/{project_id}/labels")}
    comments, are_more = _comments(names, base, project_id)
    return {
        "content": {
            **short(names, row, with_project=True),
            "text": text,
            "labels": [labels.get(str(id), str(id)) for id in row["label_ids"]],
            "cycle": names.part_names("cycle", [row["cycle_id"]] if row["cycle_id"] else [], project_id),
            "modules": names.part_names("module", row["module_ids"], project_id),
            "fields": _custom(names, row),
            **_effort(names, row["id"]),
            "sub_items": [short(names, one) for one in names.calls.get(f"{base}/sub-items")["sub_issues"]],
            "relations": _relations(names, base),
            "links": [{"title": one["title"], "url": one["url"]} for one in names.calls.get(f"{base}/links")],
            "attachments": row["attachment_count"] or None,
            "made": {"by": names.called([row["created_by"]], project_id), "at": local(row["created_at"])},
            "changed_at": local(row["updated_at"]),
            "comments": comments,
        },
        "next": more("read", given, has_more)
        or (f"These are only the newest {COMMENTS} comments." if are_more else None),
    }


def _comments(names, base, project_id):
    found = names.calls.get(f"{base}/history", activity_type="issue-comment")
    people = names.people(project_id)
    return [
        {
            "by": one["actor_detail"]["display_name"],
            "at": local(one["created_at"]),
            "text": to_markdown(one["comment_html"], people),
        }
        for one in found[-COMMENTS:]
    ], len(found) > COMMENTS


def _relations(names, base):
    found = names.calls.get(f"{base}/relations")
    return {
        RELATIONS.get(kind, kind): [{"ref": ref_of(names, row), "title": row["name"]} for row in rows]
        for kind, rows in found.items()
        if rows
    }


def _custom(names, row):
    fields = {str(field["id"]): field for field in names.fields(row["project_id"])}
    if not fields:
        return {}
    values = names.calls.ask("POST", "work-items/values/read", body={"ids": [row["id"]]})["values"]
    return {
        fields[id]["called"][0]: names.shown(fields[id], value, row["project_id"])
        for id, value in values.get(str(row["id"]), {}).items()
        if id in fields
    }


def _effort(names, item_id):
    found = names.calls.ask("POST", "work-items/effort/read", body={"ids": [item_id]})["items"].get(str(item_id), {})
    return {"estimate_minutes": found.get("estimate"), "logged_minutes": found.get("logged") or None}


@handles("read", "project", "with its statuses, labels, members, modules and cycles", f"GET {PROJECT}")
def read_project(names, given):
    known = names.project(given["ref"])
    base = f"projects/{known['id']}"
    row = names.calls.get(base)
    return {
        "content": {
            "ref": known["code"],
            "name": row["name"],
            "about": row["description"],
            "statuses": [{"name": one["name"], "group": one["group"]} for one in names.states(known["id"])],
            "labels": [one["name"] for one in names.get(f"{base}/labels")],
            "members": [
                {"name": one["pz"]["name"], "role": ", ".join(role["name"]["label"] for role in one["pz"]["roles"])}
                for one in names.get(f"{base}/members")
            ],
            "modules": [one["name"] for one in names.get(f"{base}/modules")] if row["module_view"] else [],
            "cycles": [
                {"name": one["name"], "start": one["start_date"], "end": one["end_date"]}
                for one in names.get(f"{base}/cycles")
            ]
            if row["cycle_view"]
            else [],
            "fields": [{"name": field["called"][0], "type": field["type"]} for field in names.fields(known["id"])],
        }
    }


# Making and changing


@handles("create", "work_item", "in = project", f"POST {ITEMS}", fields=FIELDS, has_more_fields=True)
def create_item(names, given):
    project, fields = names.project_or_only(given.get("in")), given["fields"]
    _refuse_unknown(names, fields, project["id"])
    body = {"name": _title(given), **_plain(names, fields, project["id"])}
    if text := given.get("text"):
        body["description_html"] = to_html(text)
    made = names.calls.ask("POST", f"projects/{project['id']}/work-items", body=body)
    _others(names, fields, project["id"], made["id"])
    return _done(names, f"{project['code']}-{made['sequence_id']}", fields)


@handles(
    "change",
    "work_item",
    "also takes the fields of its project by name",
    f"PATCH {ITEM}",
    fields=FIELDS | {"replace_all": YES_OR_NO},
    has_more_fields=True,
)
def change_item(names, given):
    row, fields = names.item(given["ref"]), given["fields"]
    project_id = row["project_id"]
    _refuse_unknown(names, {name: value for name, value in fields.items() if name != "replace_all"}, project_id)
    body = _plain(names, fields, project_id)
    if str(body.get("parent_id")) == str(row["id"]):
        raise Stop("A work item cannot be its own parent.")
    if "title" in given:
        body["name"] = _title(given)
    if "text" in given:
        keep_the_rest(row["description_html"], given)
        body["description_html"] = to_html(given["text"])
    if body:
        names.calls.ask("PATCH", f"projects/{project_id}/work-items/{row['id']}", body=body)
    _others(names, fields, project_id, row["id"], row)
    return _done(names, ref_of(names, row), fields)


def _title(given):
    if title := (given.get("title") or "").strip():
        return title
    raise Stop("title is missing.")


def _refuse_unknown(names, fields, project_id):
    if fields.keys() - FIELDS.keys():
        refuse_unknown(fields, [*FIELDS, *(field["called"][0] for field in names.fields(project_id))])


def _plain(names, fields, project_id):
    """What the server keeps with the work item itself."""
    body = {}
    for name, value in fields.items():
        match name:
            case "status":
                body["state_id"] = names.state(value, project_id)
            case "priority":
                body["priority"] = value
            case "assignees":
                body["assignee_ids"] = [names.member(one, project_id) for one in listed(value)]
            case "labels":
                body["label_ids"] = [names.label(one, project_id) for one in listed(value)]
            case "start":
                body["start_date"] = value
            case "due":
                body["target_date"] = value
            case "parent":
                body["parent_id"] = value and names.item(value)["id"]
    return body


def _others(names, fields, project_id, item_id, before=None):
    """What has an address of its own."""
    call, base = names.calls.ask, f"projects/{project_id}"
    if "estimate_minutes" in fields:
        call("PUT", f"work-items/{item_id}/effort", body={"minutes": fields["estimate_minutes"]})
    if "modules" in fields:
        wanted = {str(names.part("module", one, project_id)) for one in listed(fields["modules"])}
        there = {str(id) for id in (before or {}).get("module_ids") or ()}
        body = {"modules": sorted(wanted - there), "removed_modules": sorted(there - wanted)}
        call("POST", f"{base}/work-items/{item_id}/modules", body=body)
    if "cycle" in fields:
        _set_cycle(names, base, fields["cycle"], project_id, item_id, (before or {}).get("cycle_id"))
    has_custom = fields.keys() - FIELDS.keys()
    custom = {field["called"][0]: field for field in names.fields(project_id)} if has_custom else {}
    values = {
        str(custom[name]["id"]): names.value(custom[name], value, project_id)
        for name, value in fields.items()
        if name in custom and name not in FIELDS
    }
    if values:
        call("PUT", f"work-items/{item_id}/values", body=values)


def _set_cycle(names, base, wanted, project_id, item_id, before):
    if wanted:
        cycle = names.part("cycle", wanted, project_id)
        if str(cycle) != str(before):  # The server refuses to add it twice.
            names.calls.ask("POST", f"{base}/cycles/{cycle}/work-items", body={"issues": [item_id]})
    elif before:
        names.calls.ask("DELETE", f"{base}/cycles/{before}/work-items/{item_id}")


def _done(names, ref, fields):
    """The work item as it is now. The server leaves out assignees who only read the project, without a word."""
    row = names.calls.get(f"work-items/{ref}")
    shown = short(names, row)
    wanted = listed(fields.get("assignees")) if "assignees" in fields else []
    lost = len(wanted) > len(row["assignee_ids"])
    return {
        "content": shown,
        "next": "Somebody was not assigned, because they can only read this project." if lost else None,
    }


@handles(
    "create",
    "project",
    "text = what it is for",
    "POST projects",
    fields={"code": WORDS, "department": WORDS_OR_NOTHING},
)
def create_project(names, given):
    fields = given["fields"]
    body = {"name": _title(given), "description": given.get("text") or ""}
    if fields.get("code"):
        body["identifier"] = fields["code"].upper()
    if fields.get("department"):
        body["department"] = names.department(fields["department"])["id"]
    made = names.calls.ask("POST", "projects", body=body)
    return {"content": {"ref": made["identifier"], "name": made["name"]}}


@handles(
    "change",
    "project",
    "text = what it is for",
    f"PATCH {PROJECT}",
    fields={
        "health": {"type": ["string", "null"], "enum": ["on_track", "at_risk", "late"]},
        "reason": WORDS_OR_NOTHING,
    },
)
def change_project(names, given):
    known, fields = names.project(given["ref"]), given["fields"]
    body = {}
    if "title" in given:
        body["name"] = _title(given)
    if "text" in given:
        body["description"] = given["text"]
    if body:
        names.calls.ask("PATCH", f"projects/{known['id']}", body=body)
    if "health" in fields:
        health = {"status": fields["health"], "reason": fields.get("reason") or ""}
        names.calls.ask("PUT", f"projects/{known['id']}/health", body=health)
    return {"content": {"ref": known["code"], "name": body.get("name", known["name"])}}


@handles("comment", "work_item", "", f"POST {ITEM.replace('<uuid:pk>', '<uuid:issue_id>')}/comments")
def comment_item(names, given):
    row = names.item(given["ref"])
    path = f"projects/{row['project_id']}/work-items/{row['id']}/comments"
    html, told, hint = comment_of(given["text"], lambda words: _members(names, row["project_id"]))
    names.calls.ask("POST", path, body={"comment_html": html})
    content = {"ref": ref_of(names, row), "title": row["name"], **told}
    return {"content": content, "done": "The comment is there.", "next": hint}


def _members(names, project_id):
    if not may("GET", "projects/<uuid:project_id>/members"):
        return {}
    return {str(row["member"]): row["pz"]["name"] for row in names.get(f"projects/{project_id}/members")}
