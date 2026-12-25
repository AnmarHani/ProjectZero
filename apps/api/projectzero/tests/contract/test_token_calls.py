# SPDX-License-Identifier: AGPL-3.0-only

# ruff: noqa: F811

"""What a program can do with an access token: as whom it works, where, and when no more. Tokens that are limited to
some places are in `test_token_limits.py`."""

import logging
import re
from datetime import timedelta

import pytest
from crum import impersonate
from django.core.handlers.asgi import ASGIRequest
from django.db import transaction
from django.test import Client, RequestFactory
from django.utils import timezone

from projectzero.core import by_token, jobs
from projectzero.core.after_commit import tasks_after_commit
from projectzero.core.audit_models import AuditEntry
from projectzero.core.job_models import Job
from projectzero.core.models import OrgSettings
from projectzero.org.gate import inner
from projectzero.org.models import Token, TokenSecret
from projectzero.org.tokens import secret, service, signin
from projectzero.proj.time_models import TimeEntry
from projectzero.tests.desk import caller, desk, refusal, send  # noqa: F401
from projectzero.tests.flows import flow, node
from projectzero.tests.give import give
from projectzero.tests.office import office, task  # noqa: F401
from projectzero.tests.tokens import program, token, with_secret
from plane.db.models import APIToken, Issue, Label, Page, ProjectPage
from plane.settings.storage import S3Storage

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("access")]

LOCMEM = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
SLUG = "/api/workspaces/northwind/"


@pytest.fixture
def item(office):
    return Issue.objects.create(project=office.web, name="Banner", state=office.web.states["unstarted"])


def items_of(project):
    return f"projects/{project.id}/work-items/"


# As whom, and where


def test_a_token_works_as_its_person(office, item):
    call = program(office.sara, {"work": "write"})
    me = call("GET", "me/").json()
    assert (me["display_name"], me["token"]["areas"], me["token"]["places"]) == ("Sara", {"work": "write"}, None)
    assert me["organization"]["slug"] == "northwind"
    assert [row["name"] for row in call("GET", items_of(office.web)).json()["results"]] == ["Banner"]
    made = call("POST", items_of(office.web), {"name": "Flyer"})
    assert made.status_code == 201, made.content
    assert Issue.objects.get(name="Flyer").created_by == office.sara
    closed, unknown = (call("GET", items_of(project)) for project in (office.finance, item))
    assert (closed.status_code, closed.content) == (404, unknown.content)


@pytest.mark.feature("security")
def test_a_session_does_not_open_the_addresses_for_programs(office):
    client = Client()
    client.force_login(office.sara)
    answer = client.get("/api/v1/me/")
    assert refusal(answer) == (401, "token_not_accepted") and answer["WWW-Authenticate"] == "Bearer"


@pytest.mark.feature("security")
def test_a_token_opens_nothing_else(office):
    call = program(office.sara)
    for path in ("/api/pz/me/", f"{SLUG}projects/", "/api/users/me/", "/api/pz/me/tokens/", "/"):
        assert refusal(call("GET", path)) == (403, "token_only_v1")
    for path in ("me/tokens/", "me/tokens/areas/", "tokens/", "settings/tokens/", "ai/types/", "assistant/meta/"):
        assert refusal(call("GET", path)) == (404, "not_found")


@pytest.mark.feature("security")
def test_the_session_beside_a_token_is_left_alone(office):
    client = Client()
    client.force_login(office.vera)
    before = str(client.cookies)
    call = with_secret(token(office.sara)[1], client)
    answer = call("GET", "me/")
    assert answer.json()["display_name"] == "Sara"
    assert not answer.cookies and "Cookie" not in answer.get("Vary", "")
    refused = with_secret("pz_x", client)("GET", "/api/pz/me/")
    assert refused.status_code == 401 and not refused.cookies
    assert client.get("/api/pz/me/").json()["id"] == str(office.vera.id)
    assert str(client.cookies) == before


@pytest.mark.feature("security")
def test_every_token_that_does_not_count_gets_the_same_answer(office, make_user):
    now = timezone.now()
    ended, revoked, rotated, gone = (token(user) for user in (office.sara, office.sara, office.sara, office.adam))
    Token.objects.filter(id=ended[0].id).update(expires_at=now)
    service.revoke(office.sara, revoked[0].id)
    service.rotate(office.sara, rotated[0].id, old_ends="now", expires_at=None)
    type(office.adam).objects.filter(id=office.adam.id).update(is_active=False)
    good = token(office.sara)[1]
    secrets = ["", "nonsense", "pz_", good[:-1], good[:-1] + ("a" if good[-1] != "a" else "b"), secret.new()]
    secrets += [made[1] for made in (ended, revoked, rotated, gone)]
    answers = [with_secret(text)("GET", path) for text in secrets for path in ("me/", "nothing/")]
    answers += [Client().get("/api/v1/me/"), Client(headers={"Authorization": "Basic eA=="}).get("/api/v1/me/")]
    OrgSettings.objects.update(personal_tokens=False)
    answers.append(with_secret(good)("GET", "me/"))
    assert {(answer.status_code, answer.content, answer["WWW-Authenticate"]) for answer in answers} == {
        (401, answers[0].content, "Bearer")
    }
    OrgSettings.objects.update(personal_tokens=True)
    assert with_secret(good)("GET", "me/").status_code == 200


@pytest.mark.feature("security")
def test_one_token_at_a_time(office):
    """A server joins two headers of one name, and nobody could say which of the two counts."""
    one, two = token(office.sara)[1], token(office.vera)[1]
    headers = [(b"authorization", f"Bearer {text}".encode()) for text in (one, two)]
    scope = {"type": "http", "method": "GET", "path": "/api/v1/me/", "query_string": b"", "headers": headers}
    joined = ASGIRequest(scope, None).META["HTTP_AUTHORIZATION"]
    assert one in joined and two in joined
    for given in (joined, f"Bearer {one} {two}", f"Bearer {one}, Bearer {one}"):
        answer = Client(headers={"Authorization": given}).get("/api/v1/me/")
        assert refusal(answer) == (401, "token_not_accepted")


@pytest.mark.feature("security")
def test_the_keys_of_plane_open_nothing(office):
    """`X-Api-Key` was its header for programs."""
    [key] = APIToken.objects.bulk_create([APIToken(user=office.vera, token="plane_api_1", workspace=office.workspace)])
    other = {"X-Api-Key": key.token}
    assert program(office.sara)("GET", "me/", **other).json()["display_name"] == "Sara"
    assert refusal(Client(headers=other).get("/api/v1/me/")) == (401, "token_not_accepted")
    for path in ("/api/pz/me/", f"{SLUG}projects/"):
        assert Client(headers=other).get(path).status_code == 401


def test_after_a_rotation_the_old_secret_works_for_a_day_or_not_at_all(office):
    for old_ends, status in (("in_a_day", 200), ("now", 401)):
        made, old = token(office.sara)
        _, new = service.rotate(office.sara, made.id, old_ends=old_ends, expires_at=None)
        assert [with_secret(text)("GET", "me/").status_code for text in (old, new)] == [status, 200]
        TokenSecret.objects.exclude(ends_at=None).update(ends_at=timezone.now())
        assert [with_secret(text)("GET", "me/").status_code for text in (old, new)] == [401, 200]


@pytest.mark.feature("security")
def test_no_cookie_means_no_check_of_where_the_browser_is(office):
    elsewhere = {"Origin": "https://elsewhere.example.org"}
    client = Client(enforce_csrf_checks=True)
    call = with_secret(token(office.sara)[1], client)
    assert call("POST", items_of(office.web), {"name": "One"}, **elsewhere).status_code == 201
    client.force_login(office.sara)
    path = f"{SLUG}projects/{office.web.id}/issues/"
    refused = client.post(path, {"name": "Two"}, content_type="application/json", headers=elsewhere)
    assert refused.status_code == 403


@pytest.mark.feature("security")
def test_the_gate_wants_to_know_how_somebody_signed_in(office, settings):
    settings.MIDDLEWARE = [name for name in settings.MIDDLEWARE if "tokens.signin" not in name]
    client = Client()
    client.force_login(office.sara)
    assert client.get("/api/pz/me/").status_code == 401


# Areas


def test_what_the_token_has_no_area_for_is_refused_and_says_so(office, item):
    call = program(office.sara, {"work": "read"})
    path = f"{items_of(office.web)}{item.id}/"
    assert call("GET", path).status_code == 200
    changes = [("PATCH", path, {"name": "x"}), ("DELETE", path, None), ("POST", items_of(office.web), {"name": "x"})]
    for method, address, body in changes:
        answer = call(method, address, body)
        assert refusal(answer) == (403, "area_not_given")
        assert answer.json()["details"]["areas"] == {"work": "write"}
        assert answer.json()["message"] == (
            "This access token may not do this. It needs: Work items and projects (read and change)."
        )
    assert list(Issue.objects.values_list("name", flat=True)) == ["Banner"]
    for path in ("docs/", "requests/WEB-1/", "people/away/", "audit/", "me/personal-tasks/", "me/notifications/"):
        assert refusal(call("GET", path)) == (403, "area_not_given")
    # A question that is too long for an address is no change.
    assert call("POST", "work-items/values/read/", {"ids": [str(item.id)]}).status_code == 200


def test_the_token_never_has_more_than_the_person(office, item):
    call = program(office.vera)
    assert call("PATCH", f"{items_of(office.web)}{item.id}/", {"name": "x"}).status_code == 403
    assert call("GET", "tokens/").status_code == 404
    assert call("GET", "audit/").status_code == 403


@pytest.mark.feature("personal_tasks")
def test_a_personal_task_becomes_a_work_item_with_both_areas_only(office):
    mine = task(office.sara, "Choose a font")
    path, body = f"me/personal-tasks/{mine.id}/move/", {"project_id": str(office.web.id)}
    refused = program(office.sara, {"personal": "write", "work": "read"})("POST", path, body)
    assert refusal(refused) == (403, "area_not_given") and not Issue.objects.exists()
    assert program(office.sara, {"personal": "write", "work": "write"})("POST", path, body).status_code == 201


@pytest.mark.feature("notifications")
def test_notices_need_the_areas_of_what_they_tell(office):
    given = {"personal": "read", "work": "read", "requests": "read"}
    assert program(office.sara, given)("GET", "me/notifications/").status_code == 200
    for area in given:
        less = {key: level for key, level in given.items() if key != area}
        assert refusal(program(office.sara, less)("GET", "me/notifications/")) == (403, "area_not_given")


@pytest.mark.feature("time_tracking")
def test_time_names_only_what_the_token_has_an_area_for(office, desk):
    give(desk.omar, "editor", {"project": office.web.id})
    banner = Issue.objects.create(project=office.web, name="Banner", state=office.web.states["unstarted"])
    laptop = send(desk.sara, desk.laptop).issue
    today, now = timezone.now().date(), timezone.now()
    for one in (banner, laptop):
        TimeEntry.objects.create(issue=one, user=desk.omar, entry_date=today, minutes=30)
    TimeEntry.objects.create(issue=laptop, user=desk.omar, entry_date=today, minutes=0, started_at=now)
    names = {"work": banner.name, "requests": laptop.name}
    for more in ((), ("work",), ("requests",), ("work", "requests")):
        call = program(desk.omar, dict.fromkeys(("time", *more), "read"))
        rows = call("GET", "time/week/").json()["rows"]
        assert {row["item"]["id"]: row["item"]["name"] for row in rows} == {
            str(one.id): names[area] if area in more else None for one, area in ((banner, "work"), (laptop, "requests"))
        }
        assert all((row["item"]["sequence_id"] is None) is (row["item"]["name"] is None) for row in rows)
        running = call("GET", "time/timer/").json()["running"]["item"]
        assert (running["name"], running["project_identifier"]) == (
            (laptop.name, laptop.project.identifier) if "requests" in more else (None, None)
        )


@pytest.mark.feature("dashboards")
def test_a_card_shows_only_what_the_token_has_an_area_for(office, item):
    card = {"kind": "number", "spec": {"source": "work_items", "measures": [{"fn": "count"}]}, "filters": {}}
    shown = program(office.sara, {"dashboards": "read", "work": "read"})("POST", "dashboards/preview/", card).json()
    hidden = program(office.sara, {"dashboards": "read"})("POST", "dashboards/preview/", card).json()
    assert (shown["total"]["count"], shown.get("error")) == (1, None)
    assert (hidden["total"], hidden["error"]["code"]) == (None, "area_not_given")


@pytest.mark.feature("docs")
def test_a_search_leaves_out_docs_without_their_area(office, item):
    page = Page.objects.create(workspace=office.workspace, name="Banner sizes", owned_by=office.sara, access=0)
    ProjectPage.objects.create(workspace=office.workspace, project=office.web, page=page)
    for areas, names in (({"work": "read"}, []), ({"work": "read", "docs": "read"}, ["Banner sizes"])):
        found = program(office.sara, areas)("GET", "search/?search=Banner&workspace_search=true").json()["results"]
        assert [row["name"] for row in found["page"]] == names
        assert [row["name"] for row in found["issue"]] == ["Banner"]


@pytest.mark.feature("requests")
def test_the_tree_shows_request_types_with_their_area_only(desk):
    kinds = {}
    for area in ("requests", "docs"):
        tree = program(desk.mona, {"work": "read", area: "read"})("GET", "tree/").content.decode()
        kinds[area] = set(re.findall(r'"kind": ?"(\w+)"', tree))
    assert "type" in kinds["requests"] and "type" not in kinds["docs"]


@pytest.mark.feature("automations")
def test_the_address_that_starts_an_automation_is_not_told(office):
    give(office.sara, "manager", {"project": office.web.id})
    words = node("n2", "set_values", rows=[{"name": "all", "value": "{{ trigger }}"}])
    rule = flow(office.sara, office.web, node("n1", "webhook", answer="Thank you"), words)
    assert caller(office.sara)("GET", f"automation/flows/{rule.id}/").json()["hooks"]
    assert program(office.sara)("GET", f"automation/flows/{rule.id}/").json()["hooks"] == {}


# Paths


@pytest.mark.feature("security")
def test_there_is_one_way_to_write_a_path(office, item):
    call, path = program(office.sara), f"/api/v1/{items_of(office.web)}"
    assert call("GET", path).content == call("GET", path[:-1]).content
    for wrong in (
        path + "/",
        path.replace("/work-items", "//work-items"),
        f"{path}../../../me/",
        "/api/v1/",
    ):
        assert call("GET", wrong).status_code == 404, wrong
    client = Client(RAW_URI=path.replace("/work-items/", "%2Fwork-items%2f"))
    assert refusal(with_secret(token(office.sara)[1], client)("GET", path)) == (404, "not_found")
    # A name of ours or of Plane is no name for programs.
    for inside in (
        f"pz/projects/{office.web.id}/task-types/",
        f"workspaces/northwind/projects/{office.web.id}/issues/",
    ):
        assert call("GET", inside).status_code == 404


@pytest.mark.feature("security")
def test_a_method_without_a_row_is_refused(office, item):
    call, path = program(office.sara), f"{items_of(office.web)}{item.id}/"
    for method in ("PUT", "OPTIONS", "POST", "TRACE"):
        answer = call(method, path)
        assert refusal(answer) == (405, "method_not_allowed") and answer["Allow"] == "DELETE, GET, PATCH"
    head = call("HEAD", path)
    assert (head.status_code, head.content) == (200, b"")
    reads = program(office.sara, {"work": "read"})
    override = {"X-HTTP-Method-Override": "DELETE", "X-Method-Override": "DELETE"}
    assert reads("GET", path, **override).status_code == 200
    assert Issue.objects.filter(id=item.id).exists()


# Calls that follow each other


@pytest.mark.feature("security", "speed")
def test_answers_are_not_shared_between_a_session_and_a_token(office, settings):
    """The app keeps a list of labels for each person. A token may show less, so neither gets the other's."""
    settings.CACHES = LOCMEM
    client = Client()
    client.force_login(office.sara)
    with_token = program(office.sara, {"work": "read"})

    def session():
        return len(client.get(f"{SLUG}labels/").json())

    def labels():
        return with_token("GET", "project-labels/").json()["total_count"]

    Label.objects.create(workspace=office.workspace, project=office.web, name="One")
    assert labels() == 1
    Label.objects.create(workspace=office.workspace, project=office.web, name="Two")
    assert session() == 2  # The answer to the token was not kept.
    Label.objects.create(workspace=office.workspace, project=office.web, name="Three")
    assert (session(), labels(), session()) == (2, 3, 2)


def test_the_calls_of_a_token_in_a_minute_are_counted(office, settings, monkeypatch):
    settings.CACHES, settings.PZ_TOKEN_CALLS_PER_MINUTE = LOCMEM, 2
    monkeypatch.setattr("projectzero.org.tokens.signin.time", lambda: 1_800_000_010)
    call, other = program(office.sara), program(office.sara)
    assert [call("GET", "me/").status_code for _ in range(2)] == [200, 200]
    refused = call("GET", "me/")
    assert refusal(refused) == (429, "too_many_calls") and refused["Retry-After"] == "50"
    assert other("GET", "me/").status_code == 200
    monkeypatch.setattr("projectzero.org.tokens.signin.time", lambda: 1_800_000_060)
    assert call("GET", "me/").status_code == 200


def test_the_last_use_is_written_once_a_minute(office):
    made, text = token(office.sara)
    call = with_secret(text)
    call("GET", "me/")
    first = Token.objects.get(id=made.id).last_used_at
    call("GET", "me/")
    assert first and Token.objects.get(id=made.id).last_used_at == first
    Token.objects.update(last_used_at=first - timedelta(minutes=2))
    call("GET", "me/")
    assert Token.objects.get(id=made.id).last_used_at > first


# What stays of a call


@pytest.mark.feature("audit")
def test_the_log_names_the_token(office, item, caplog):
    made, text = token(office.sara, name="Nightly")
    give(office.sara, "manager", {"project": office.web.id})
    path = f"{items_of(office.web)}{item.id}/"
    logger = logging.getLogger("plane.api.request")
    logger.addHandler(caplog.handler)
    try:
        with caplog.at_level(logging.INFO, logger="plane.api.request"):
            assert with_secret(text)("DELETE", path + "?x=1").status_code == 204
    finally:
        logger.removeHandler(caplog.handler)
    entry = AuditEntry.objects.get(action="work_item.deleted")
    assert (entry.actor_id, entry.via["name"], entry.via["id"]) == (office.sara.id, "Nightly", str(made.id))
    assert f"DELETE /api/v1/{path}?x=1 204" in caplog.text and text not in caplog.text

    other = Issue.objects.create(project=office.web, name="Two", state=office.web.states["unstarted"])
    client = Client()
    client.force_login(office.sara)
    assert client.delete(f"{SLUG}projects/{office.web.id}/issues/{other.id}/").status_code == 204
    assert AuditEntry.objects.get(action="work_item.deleted", target_id=str(other.id)).via is None


@pytest.mark.feature("audit", "security")
def test_each_refused_call_leaves_one_line_without_the_secret(office, monkeypatch):
    lines = []
    monkeypatch.setattr(signin.logger, "info", lambda text, *values: lines.append(text % values))
    ended, old = token(office.sara)
    Token.objects.filter(id=ended.id).update(expires_at=timezone.now())
    made, text = token(office.sara, {"work": "read"}, [{"project": office.web.id}])
    never = secret.new()
    calls = [
        (old, "me/", "token_not_accepted", ended.id),
        (never, "me/", "token_not_accepted", "unknown"),
        ("nonsense", "me/", "token_not_accepted", "unknown"),
        (text, "/api/pz/me/", "token_only_v1", made.id),
        (text, "nothing/", "not_found", made.id),
        (text, "docs/", "area_not_given", made.id),
        (text, "projects/", "closed_to_limited", made.id),
    ]
    for given, path, code, id in calls:
        assert refusal(with_secret(given)("GET", path))[1] == code
        assert lines == [f"Refused a call with a token: {code}, from 127.0.0.1, token {id}"]
        assert given not in lines.pop()
    assert with_secret(text)("GET", "me/").status_code == 200 and lines == []


@pytest.mark.feature("audit", "jobs")
def test_a_job_that_a_token_started_names_it_and_has_all_rights_of_the_person(office, monkeypatch):
    seen = []
    monkeypatch.setattr(jobs, "_handlers", {})
    jobs.handler("look")(lambda payload: seen.append((by_token.current(), by_token.via())))
    used = by_token.Used(office.web.id, "Nightly", office.sara.id, {"work": "read"}, ())
    with by_token.use(used):
        id = jobs.enqueue("look", {}, dispatch=False)
        assert by_token.current() == used
    assert Job.objects.get(id=id).via["name"] == "Nightly"
    jobs.run_job(id)
    assert seen == [(None, {"id": str(office.web.id), "name": "Nightly", "user": str(office.sara.id)})]
    assert by_token.via() is None


@pytest.mark.feature("automations")
def test_revoking_says_what_goes_on_without_the_token(office):
    give(office.sara, "manager", {"project": office.web.id})
    made, text = token(office.sara)
    rule = {
        "place": {"project": str(office.web.id)},
        "name": "Welcome",
        "trigger": {"kind": "created"},
        "state": "on",
        "actions": [{"kind": "comment", "text": "Hello"}],
        "conditions": {},
    }
    answer = with_secret(text)("POST", "automation/rules/", rule)
    assert answer.status_code == 201, answer.content
    gone = caller(office.sara)("DELETE", f"me/tokens/{made.id}/").json()
    assert gone == {"goes_on": [{"kind": "rule", "id": answer.json()["id"], "name": "Welcome"}]}


@pytest.mark.feature("files")
def test_a_link_to_a_file_does_not_outlast_the_token_by_much(office):
    def seconds():
        return int(re.search(r"Expires=(\d+)", S3Storage().generate_presigned_url("a.pdf"))[1])

    usual, now = seconds(), timezone.now().timestamp()
    with by_token.use(by_token.Used(office.web.id, "Nightly", office.sara.id, {}, None)):
        short = seconds()
    # The link has a length or a time, as the storage signs it.
    assert (usual - short) >= 3000 and (short == 300 or 200 < short - now <= 301)


@pytest.mark.feature("security")
def test_a_call_inside_the_server_keeps_to_the_token(office, item):
    """Nothing makes one for a token yet."""
    path = f"{SLUG}projects/{office.web.id}/issues/{item.id}/"
    request = RequestFactory().post("/")
    request.user, request.pz_signed_in_by = office.sara, by_token.TOKEN
    used = by_token.Used(item.id, "Nightly", office.sara.id, {"work": "read"}, None)
    with impersonate(office.sara), transaction.atomic(), tasks_after_commit(), by_token.use(used):
        assert inner.call(request, "GET", path)[0] == 200
        assert inner.call(request, "PATCH", path, {"name": "x"})[0] == 403
        assert inner.call(request, "GET", "/api/pz/ai/types/")[0] == 404
    assert Issue.objects.get().name == "Banner"
