# SPDX-License-Identifier: AGPL-3.0-only

"""Docs in projects. A `ref` is doc:CAFE/<ID>, because a doc is opened in its project."""

from projectzero.mcp.calls import Stop
from projectzero.mcp.names import is_id, local
from projectzero.mcp.tools.kinds import YES_OR_NO, handles, keep_the_rest, more, page_of, part_of
from projectzero.mcp.writing import to_html, to_markdown

DOCS = "projects/<uuid:project_id>/docs"
# In how many pages of a hundred a doc is looked for by its name.
SEARCHED = 5


@handles("find", "doc", "in = project; text = part of its title", "GET docs")
def find_docs(names, given):
    project = names.project(given["in"]) if given.get("in") else None
    found = names.calls.get("docs", q=given.get("text"), project=project and project["id"], page=page_of(given))
    return {
        "content": [
            {
                "ref": _ref(row["project"]["identifier"], row["id"]),
                "title": row["name"],
                "project": row["project"]["label"],
                "owner": row["owner_label"],
                "changed_at": local(row["updated_at"]),
            }
            for row in found["results"]
        ],
        "total": found["total"],
        "next": more("find", given, found["next_page"]),
    }


def _ref(code, id):
    return f"doc:{code}/{id}"


def _path(names, ref):
    """`(the code of its project, the address)`"""
    code, mark, id = ref.partition("/")
    if mark and is_id(id):
        project = names.project(code)
        return project["code"], f"projects/{project['id']}/docs/{id}"
    if is_id(ref):
        raise Stop("A doc is opened in its project.", "Write doc:CAFE/ and the ID. find gives it as ref.")
    rows, page = [], 1
    while page:
        if page > SEARCHED:
            raise Stop("This name fits too many docs.", "Write the ref, which find gives.")
        found = names.calls.get("docs", q=ref, per_page=100, page=page)
        rows, page = rows + found["results"], found["next_page"]
    row = names.pick(
        "doc", ref, rows, lambda row: (row["name"],), lambda row: _ref(row["project"]["identifier"], row["id"])
    )
    return row["project"]["identifier"], f"projects/{row['project']['id']}/docs/{row['id']}"


@handles("read", "doc", "with its text", "GET docs", f"GET {DOCS}/<uuid:page_id>")
def read_doc(names, given):
    code, path = _path(names, given["ref"])
    row = names.calls.get(path)
    text, has_more = part_of(to_markdown(row["description_html"], names.people(path.split("/")[1])), given)
    return {
        "content": {
            "ref": _ref(code, row["id"]),
            "title": row["name"],
            "text": text,
            "changed_at": local(row["updated_at"]),
            "locked": row["is_locked"] or None,
            "archived_at": row["archived_at"],
        },
        "page": page_of(given),
        "next": more("read", given, has_more),
    }


@handles("create", "doc", "in = project", f"POST {DOCS}", fields={"private": YES_OR_NO})
def create_doc(names, given):
    project = names.project_or_only(given.get("in"))
    body = {
        "name": _title(given),
        "description_html": to_html(given.get("text") or ""),
        "access": 1 if given["fields"].get("private") else 0,
    }
    made = names.calls.ask("POST", f"projects/{project['id']}/docs", body=body)
    return {"content": {"ref": _ref(project["code"], made["id"]), "title": made["name"]}}


@handles(
    "change",
    "doc",
    "",
    "GET docs",
    f"PATCH {DOCS}/<uuid:page_id>/content",
    fields={"replace_all": YES_OR_NO},
)
def change_doc(names, given):
    code, path = _path(names, given["ref"])
    if "text" in given:
        keep_the_rest(names.calls.get(path)["description_html"], given)
        names.calls.ask("PATCH", f"{path}/content", body={"description_html": to_html(given["text"])})
    if "title" in given:
        names.calls.ask("PATCH", path, body={"name": _title(given)})
    row = names.calls.get(path)
    return {"content": {"ref": _ref(code, row["id"]), "title": row["name"]}}


def _title(given):
    if title := (given.get("title") or "").strip():
        return title
    raise Stop("title is missing.")
