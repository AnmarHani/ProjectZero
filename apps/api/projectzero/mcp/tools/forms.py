# SPDX-License-Identifier: AGPL-3.0-only

"""Forms, what they ask and what was answered."""

from uuid import uuid4

from projectzero.ai.spelling import same_spelling
from projectzero.mcp.calls import Stop
from projectzero.mcp.names import id_in
from projectzero.mcp.tools.kinds import PAGE, WORDS, YES_OR_NO, by_name, handles, more, page_of

FORM = "forms/<uuid:form_id>"
# An answer can be long, so a page has fewer than the server gives at once.
ANSWERS = 10
WITH_OPTIONS = ("choice", "dropdown", "choices", "ranking")
TYPES = (
    "short_text",
    "long_text",
    *WITH_OPTIONS,
    "yes_no",
    "number",
    "date",
    "time",
    "scale",
    "stars",
    "email",
    "phone",
    "link",
    "person",
    "file",
    "section",
)
QUESTION = {
    "type": "object",
    "properties": {
        "type": {"type": "string", "enum": list(TYPES)},
        "title": WORDS,
        "help": WORDS,
        "required": YES_OR_NO,
        "options": {"type": "array", "items": {"type": ["string", "integer"]}},
    },
    "required": ["type"],
}


@handles("find", "form", "text = part of its name", "GET forms")
def find_forms(names, given):
    word = same_spelling(given.get("text") or "")
    found = [row for row in names.calls.get("forms")["results"] if word in same_spelling(row["name"])]
    start = (page_of(given) - 1) * PAGE
    return {
        "content": [_short(row) for row in found[start : start + PAGE]],
        "total": len(found),
        "next": more("find", given, len(found) > start + PAGE),
    }


def _short(row):
    return {
        "ref": f"form:{row['id']}",
        "name": row["name"],
        "state": row["state"],
        "answers": row["answers"],
        "anonymous": row["anonymous"] or None,
        "owner": row["owner"] and row["owner"]["display_name"],
    }


def _id(names, wanted):
    return (
        id_in(wanted)
        or names.pick("form", wanted, names.calls.get("forms")["results"], lambda row: (row["name"],))["id"]
    )


@handles("read", "form", "what it asks", f"GET {FORM}")
def read_form(names, given):
    row = names.calls.get(f"forms/{_id(names, given['ref'])}")
    return {
        "content": {
            **_short(row),
            "address": row["address"],
            "about": row["draft"]["description"],
            "questions": [
                {
                    "question": item["title"],
                    "type": item["type"],
                    "required": item.get("required") or None,
                    "help": item["help"],
                    "options": [each["label"] for each in item.get("options", ())],
                }
                for item in row["draft"]["items"]
            ],
        },
        "next": 'The answers: find with kind="form_answer" and in = this ref, or report with kind="form".',
    }


@handles(
    "find",
    "form_answer",
    "in = form; from, to = days; text = a word in the answers",
    f"GET {FORM}/answers",
    f"GET {FORM}",
)
def find_answers(names, given):
    if not given.get("in"):
        raise Stop("in is missing: the answers of which form?", 'Look with find, kind="form".')
    id = _id(names, given["in"])
    titles = {item["id"]: item["title"] for item in names.calls.get(f"forms/{id}")["draft"]["items"]}
    query = {name: given.get(name) for name in ("from", "to")}
    query |= {"q": given.get("text"), "offset": (page_of(given) - 1) * ANSWERS}
    found = names.calls.get(f"forms/{id}/answers", **query)
    hidden = "The form is anonymous. Its answers are shown when there are five of them." if found["hidden"] else None
    return {
        "content": [
            {
                "ref": f"form_answer:{row['id']}",
                "by": row["person"] and row["person"]["display_name"],
                "day": row["day"],
                "answers": by_name((titles.get(key, key), value["text"]) for key, value in row["values"].items()),
                "files": [file["name"] for file in row["files"]],
            }
            for row in found["results"][:ANSWERS]
        ],
        "total": found["count"],
        "next": hidden or more("find", given, found["count"] > page_of(given) * ANSWERS),
    }


@handles("report", "form", "in = form: the answers of each question counted", f"GET {FORM}/summary")
def report_form(names, given):
    if not given.get("in"):
        raise Stop("in is missing: which form?", 'Look with find, kind="form".')
    found = names.calls.get(f"forms/{_id(names, given['in'])}/summary")
    # Beside "bars", the server's "total" counts only what people wrote in "Other".
    questions = [
        {
            "other" if key == "total" and "bars" in one else key: value
            for key, value in one.items()
            if key not in ("id", "asked")
        }
        for one in found["questions"]
    ]
    hidden = "The form is anonymous. Its answers are shown when there are five of them." if found["hidden"] else None
    return {"content": {**found, "questions": questions, "hidden": found["hidden"] or None}, "next": hidden}


@handles(
    "create",
    "form",
    'text = introduction. questions = [{"type", "title", "help", "required", "options"}], with a type of '
    f"{', '.join(TYPES)}. Makes a draft",
    "POST forms",
    f"PATCH {FORM}",
    fields={"questions": {"type": "array", "items": QUESTION}},
)
def create_form(names, given):
    if not (given.get("title") or "").strip():
        raise Stop("title is missing.")
    items = [_item(question) for question in given["fields"].get("questions", ())]
    made = names.calls.ask("POST", "forms", body={})
    draft = made["draft"] | {
        "title": given["title"],
        "description": given.get("text") or "",
        "language": "ar" if any("\u0600" <= letter <= "\u06ff" for letter in given["title"]) else "en",
        "items": items,
    }
    names.calls.ask("PATCH", f"forms/{made['id']}", body={"draft": draft, "revision": made["revision"]})
    return {
        "content": _short(names.calls.get(f"forms/{made['id']}")),
        "next": 'It is a draft. When the person agrees, change with this ref and fields {"publish": true} opens it. '
        "Who may answer is set in the app.",
    }


def _item(question):
    item = {
        "id": _new_id(),
        "type": question["type"],
        "title": question.get("title") or "",
        "help": question.get("help") or "",
    }
    if question["type"] != "section":
        item["required"] = question.get("required") is True
    if question["type"] in WITH_OPTIONS:
        item["options"] = [{"id": _new_id(), "label": str(each)} for each in question.get("options") or ()]
    return item


def _new_id():
    return f"q{uuid4().hex[:8]}"


@handles(
    "change",
    "form",
    "",
    f"PATCH {FORM}",
    f"POST {FORM}/publish",
    fields={"publish": {"type": "boolean", "enum": [True]}, "open": YES_OR_NO},
)
def change_form(names, given):
    id, fields = _id(names, given["ref"]), given["fields"]
    if "title" in given or "text" in given:
        row = names.calls.get(f"forms/{id}")
        new = {"title": given.get("title"), "description": given.get("text")}
        draft = row["draft"] | {key: value for key, value in new.items() if value is not None}
        names.calls.ask("PATCH", f"forms/{id}", body={"draft": draft, "revision": row["revision"]})
    if fields.get("publish"):
        names.calls.ask("POST", f"forms/{id}/publish", body={})
    if "open" in fields:
        names.calls.ask("PATCH", f"forms/{id}", body={"is_open": fields["open"]})
    return {"content": _short(names.calls.get(f"forms/{id}"))}
