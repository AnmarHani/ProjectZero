# SPDX-License-Identifier: AGPL-3.0-only

"""Requests to departments, and the approvals they wait for."""

from projectzero.ai.spelling import same_spelling
from projectzero.mcp.calls import Stop, may
from projectzero.mcp.names import code_in, comment_of, id_in, local
from projectzero.mcp.tools.kinds import (
    PAGE,
    WORDS,
    WORDS_OR_NOTHING,
    by_name,
    handles,
    more,
    page_of,
    refuse_unknown,
)
from projectzero.mcp.tools.work import PRIORITY
from projectzero.mcp.writing import to_markdown

# So many different words after @ are looked up in one comment.
MOST_NAMED = 10

STATUSES = ("waiting_for_approval", "open", "in_progress", "resolved", "late")
# What `action` may be, with the last word of its address. Sending again after a change was asked for is another one.
ACTIONS = {
    "send": "submit",
    "take": "take",
    "release": "release",
    "resolve": "resolve",
    "confirm": "confirm",
    "reopen": "reopen",
    "cancel": "cancel",
}
# The server gives pages of a hundred at most. A text is searched in the newest of them.
SEARCHED = 100
COMMENTS = 20


@handles(
    "find",
    "request",
    "in = mine (default), to_resolve or a department; status = " + ", ".join(STATUSES),
    "GET me/requests",
)
def find_requests(names, given):
    where, status = (given.get("in") or "mine").strip(), given.get("status")
    start = (page_of(given) - 1) * PAGE
    text = same_spelling(given.get("text") or "")
    own = where in ("mine", "to_resolve")
    if status and status not in STATUSES:
        raise Stop(f"status must be one of: {', '.join(STATUSES)}.")
    if status == "late" and where == "mine":
        raise Stop(
            "Whether your own requests are late is for those who work on them.",
            "status=late works with in = to_resolve or a department.",
        )
    # These two lists cannot be asked for a word or a status, so they are looked through here.
    sifts = bool(text or (own and status))
    query = {"per_page": SEARCHED} if sifts else {"cursor": start, "per_page": PAGE}
    if own:
        found = names.calls.get("me/requests" if where == "mine" else "me/to-resolve", **query)
    else:
        department = names.department(where)
        found = names.calls.get(f"departments/{department['id']}/requests", **query, filter=status)
    if not sifts:
        return {
            "content": [_short(row) for row in found["results"]],
            "page": page_of(given),
            "next": more("find", given, found["next_cursor"]),
        }
    rows = [
        short
        for row in found["results"]
        if (short := _short(row))
        and text in same_spelling(f"{short['title']} {short['ref']}")
        and (not own or not status or _has(row, status))
    ]
    beyond = f"Only the newest {SEARCHED} requests were searched." if found["next_cursor"] else None
    return {
        "content": rows[start : start + PAGE],
        "page": page_of(given),
        "total": len(rows),
        "next": more("find", given, len(rows) > start + PAGE) or beyond,
    }


def _has(row, status):
    pz = row.get("pz") or row
    return ((pz.get("target") or {}).get("state") if status == "late" else pz["status"]["standard"]) == status


def _short(row):
    """A request in a list. Its rows have two forms, of which one keeps what is ours apart."""
    pz = row.get("pz") or row
    step = pz.get("step") or {}
    waits = pz.get("waiting_for") or step.get("waiting_for") or []
    status = pz["status"]
    return {
        "ref": pz.get("number") or pz.get("ref") or f"request:{row['id']}",
        "title": row["name"],
        "type": pz["type"]["label"],
        "status": status.get("phrase") or status["label"],
        "priority": None if row["priority"] == "none" else row["priority"],
        "requester": pz["requester"] and pz["requester"]["display_name"],
        "assignees": [one["display_name"] for one in pz.get("assignees") or ()],
        "waiting_for": [one if isinstance(one, str) else one["display_name"] for one in waits],
    }


def _get(names, ref):
    code = code_in(ref)
    known = id_in(ref) or (code and "-".join(code))
    if not known:
        raise Stop("This is not the reference of a request.", "Write it like IT-14. find gives it as ref.")
    return names.calls.get(f"requests/{known}")


@handles("read", "request", "with its answers, comments, way and what you may do", "GET requests/<str:ref>")
def read_request(names, given):
    row = _get(names, given["ref"])
    pz = row["pz"]
    comments = names.calls.get(f"requests/{row['id']}/comments")["results"]
    people = names.people()
    return {
        "content": {
            **_short(row),
            "department": pz["department"]["label"],
            "answers": by_name(
                (one["label"], one["display"] or one["value"] or ", ".join(file["name"] for file in one["files"]))
                for section in pz["answers"]
                for one in section["items"]
            ),
            "you_may": pz["actions"],
            "sent_at": local(pz["submitted_at"]),
            "resolved_at": local(pz["resolved_at"]),
            "files": [file["name"] for file in pz["files"]],
            "statuses": [one["label"] for one in pz["statuses"]],
            "can_be_given_to": [one["display_name"] for one in pz["assignable"]],
            "comments": [
                {
                    "by": one["actor_detail"] and one["actor_detail"]["display_name"],
                    "at": local(one["created_at"]),
                    "private": one["pz"]["private"] or None,
                    "text": to_markdown(one["comment_html"], people),
                }
                for one in comments[-COMMENTS:]
            ],
        },
        "next": f"These are only the newest {COMMENTS} of {len(comments)} comments. "
        f"call_api GET requests/{row['id']}/comments has all."
        if len(comments) > COMMENTS
        else None,
    }


@handles("find", "request_type", "what can be asked for; text = part of a name", "GET portal/types")
def find_types(names, given):
    return {
        "content": [
            {
                "ref": f"request_type:{row['id']}",
                "name": row["name"]["label"],
                "department": group["department"]["name"]["label"],
            }
            for group in names.get("portal/types", q=given.get("text") or "")["results"]
            for row in group["types"]
        ]
    }


def _type(names, wanted):
    if id := id_in(wanted):
        return names.get(f"portal/types/{id}")
    rows = [row for group in names.get("portal/types", q="")["results"] for row in group["types"]]
    found = names.pick(
        "request_type", wanted, rows, lambda row: (row["name"]["label"], row["name"]["en"], row["name"]["ar"])
    )
    return names.get(f"portal/types/{found['id']}")


def _questions(type):
    """`{name: question}`"""
    return by_name(
        (question["label"]["label"], question)
        for section in type["form"]["sections"]
        for question in section["questions"]
    )


@handles("read", "request_type", "the questions it asks and who approves", "GET portal/types/<uuid:type_id>")
def read_type(names, given):
    type = _type(names, given["ref"])
    return {
        "content": {
            "ref": f"request_type:{type['id']}",
            "name": type["name"]["label"],
            "department": type["department"]["name"]["label"],
            "questions": [
                {
                    "name": name,
                    "type": one["type"],
                    "required": one["required"] or None,
                    "help": one["help"]["label"],
                    "options": [each["label"]["label"] for each in one["options"]],
                    "only_sometimes": "only_when" in one or None,
                }
                for name, one in _questions(type).items()
            ],
            "approvals": len(type["steps"]),
        },
        "next": 'create with kind="request", in = this ref, title, and fields = the answers by question.',
    }


def _answers(names, type, fields):
    questions = {
        name: {"id": one["field_id"], "type": one["type"], "options": one["options"], "called": (name,)}
        for name, one in _questions(type).items()
    }
    refuse_unknown(fields, questions)
    return {str(questions[name]["id"]): names.value(questions[name], value) for name, value in fields.items()}


@handles(
    "create",
    "request",
    "in = request type; fields = answers by question. Makes a draft, which change sends",
    "POST requests",
    "GET portal/types/<uuid:type_id>",
    has_more_fields=True,
)
def create_request(names, given):
    if not given.get("in"):
        raise Stop("in is missing: which type of request?", 'Look with find, kind="request_type".')
    type = _type(names, given["in"])
    body = {
        "type": type["id"],
        "title": given.get("title") or "",
        "answers": _answers(names, type, given["fields"]),
    }
    if given.get("text"):
        raise Stop(
            "A request has no text of its own.", "Put it into one of the answers. read its type for the questions."
        )
    made = names.calls.ask("POST", "requests", body=body)
    ref = f"request:{made['id']}"
    return {
        "content": {"ref": ref, "type": type["name"]["label"], "status": made["status"]["label"]},
        "next": "It is a draft that nobody else sees. When the person agrees, send it: change with this ref and "
        'fields {"action": "send"}.',
    }


@handles(
    "change",
    "request",
    "a draft also takes a title, and answers by question",
    "PATCH requests/<str:ref>",
    "POST requests/<uuid:request_id>/submit",
    fields={
        "action": {"type": "string", "enum": list(ACTIONS)},
        "priority": PRIORITY,
        "assignee": WORDS_OR_NOTHING,
        "status": WORDS,
    },
    has_more_fields=True,
)
def change_request(names, given):
    row = _get(names, given["ref"])
    fields, base, call = given["fields"], f"requests/{row['id']}", names.calls.ask
    if given.get("text"):
        raise Stop("A request has no text of its own.", "Change one of its answers by the name of the question.")
    ours = {name: fields.pop(name) for name in ("action", "priority", "assignee", "status") if name in fields}
    if fields or "title" in given:
        body = {"title": given["title"]} if "title" in given else {}
        if fields:
            body["answers"] = _answers(names, _type(names, row["pz"]["type"]["id"]), fields)
        call("PATCH", base, body=body)
    if "priority" in ours:
        call("POST", f"{base}/priority", body={"priority": ours["priority"]})
    if "assignee" in ours:
        wanted = ours["assignee"]
        chosen = (
            wanted and names.pick("person", wanted, row["pz"]["assignable"], lambda each: (each["display_name"],))["id"]
        )
        call("POST", f"{base}/assign", body={"resolver": chosen or None})
    if "status" in ours:
        one = names.pick(
            "status", ours["status"], row["pz"]["statuses"], lambda each: (each["label"], each["standard"])
        )
        call("POST", f"{base}/status", body={"status": one["standard"], "id": one["id"]})
    if "action" in ours:
        asked_to_change = row["pz"]["status"]["standard"] == "changes_requested"
        last = "resubmit" if ours["action"] == "send" and asked_to_change else ACTIONS[ours["action"]]
        call("POST", f"{base}/{last}", body={})
    return {"content": _short(names.calls.get(base))}


@handles(
    "comment",
    "request",
    "private = true keeps it among those who work on it",
    "POST requests/<uuid:request_id>/comments",
)
def comment_request(names, given):
    row = _get(names, given["ref"])
    private = given.get("private") is True

    def readers(words):
        path = f"requests/{row['id']}/mentions"
        found = (names.get(path, q=word, private=private)["results"] for word in words[:MOST_NAMED])
        return {str(one["id"]): one["display_name"] for some in found for one in some}

    html, told, hint = comment_of(given["text"], readers)
    body = {"body": html, "private": private}
    names.calls.ask("POST", f"requests/{row['id']}/comments", body=body)
    open_to = "those who work on it" if private else "everybody who can open the request, also the requester"
    return {
        "content": {"ref": row["pz"]["number"], "title": row["name"], **told},
        "done": f"The comment is there, for {open_to}.",
        "next": hint,
    }


# Approvals


@handles("find", "approval", "what waits for you; status = decided for what you decided", "GET me/approvals")
def find_approvals(names, given):
    if given.get("status") not in (None, "", "waiting", "decided"):
        raise Stop("status must be waiting or decided.")
    query = {"cursor": (page_of(given) - 1) * PAGE, "per_page": PAGE}
    if given.get("status") == "decided":
        query["decided"] = 1
    found = names.calls.get("me/approvals", **query)
    return {
        "content": [
            {
                "ref": f"approval:{row['pz']['assignment']['id']}",
                "request": row["pz"]["number"],
                "title": row["name"],
                "type": row["pz"]["type"]["label"],
                "requester": row["pz"]["requester"]["display_name"],
                "step": row["pz"]["assignment"]["step"]["name"],
                "waiting_since": local(row["pz"]["assignment"]["waiting_since"]),
                "decision": row["pz"]["assignment"].get("decision"),
            }
            for row in found["results"]
        ],
        "next": more("find", given, found["next_cursor"])
        or (
            'Read the request itself with read and the code under "request".'
            if may("GET", "requests/<str:ref>")
            else None
        ),
    }


@handles(
    "change",
    "approval",
    "decides it, by its ref or the number of its request",
    "GET me/approvals",
    "POST approvals/<uuid:assignment_id>/decide",
    fields={"decision": {"type": "string", "enum": ["approve", "reject", "send_back"]}, "comment": WORDS_OR_NOTHING},
)
def decide(names, given):
    fields = given["fields"]
    if not fields.get("decision"):
        raise Stop("decision is missing in fields.")
    id = id_in(given["ref"]) or _waiting(names, given["ref"])
    body = {"decision": fields["decision"], "comment": fields.get("comment") or ""}
    answer = names.calls.ask("POST", f"approvals/{id}/decide", body=body)
    return {"content": {"request": _short(answer["request"]), "decision": answer["recorded"]["decision"]}}


def _waiting(names, number):
    """What waits under exactly this number. Never by a title: a decision cannot be taken back."""
    code, cursor, waiting = code_in(number), 0, []
    if not code:
        raise Stop(
            "An approval goes by its ref or by the number of its request.", 'find with kind="approval" has both.'
        )
    while cursor is not None:
        found = names.calls.get("me/approvals", cursor=cursor, per_page=100)
        waiting += [row["pz"]["assignment"] for row in found["results"] if code_in(row["pz"]["number"]) == code]
        cursor = found["next_cursor"]
    if len(waiting) == 1:
        return waiting[0]["id"]
    if waiting:
        raise Stop(
            "More than one step of this request waits for your decision.",
            "Write the ref of the one you mean.",
            {"choices": [{"name": one["step"]["name"], "ref": f"approval:{one['id']}"} for one in waiting]},
        )
    raise Stop(
        "Nothing waits for your decision under this number.",
        'It may be decided already: find with kind="approval" and status="decided" tells.',
    )
