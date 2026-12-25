# SPDX-License-Identifier: AGPL-3.0-only

"""A dashboard as a PDF. The live server is replaced by a stand-in that keeps the model it is sent."""

import base64
import json
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
import requests

from projectzero.core import branding, i18n
from projectzero.core.audit_models import AuditEntry
from projectzero.core.models import OrgSettings
from projectzero.ins import dashboard_pdf
from projectzero.ins.dashboard_models import Dashboard
from projectzero.items import values
from projectzero.items.field_models import Field, FieldRole
from projectzero.org import changes, roles, teams
from projectzero.tests.desk import caller, refusal
from projectzero.tests.give import give
from plane.db.models import FileAsset, Issue, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("dashboards")]

PDF = b"%PDF-1.7 a file"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
COUNT = [{"fn": "count"}]


class Live:
    """Answers as the live server would, and keeps what it was sent."""

    def __init__(self):
        self.sent, self.answer = [], SimpleNamespace(status_code=200, content=PDF, text="")
        self.failure = None

    def __call__(self, url, *, data, headers, timeout):
        self.sent.append(SimpleNamespace(url=url, model=json.loads(data), headers=headers, timeout=timeout))
        if self.failure:
            raise self.failure
        return self.answer

    @property
    def model(self):
        return self.sent[-1].model


@pytest.fixture
def live(monkeypatch, settings):
    settings.LIVE_URL = "http://live.test/live/"
    settings.LIVE_SERVER_SECRET_KEY = "shared-secret"
    stand_in = Live()
    monkeypatch.setattr(dashboard_pdf.requests, "post", stand_in)
    return stand_in


@pytest.fixture
def numbers(monkeypatch):
    """Fixed results for renderer limits, rounding, timestamps and failure cases."""
    asked = []

    def give(results):
        def card_data(user, card, filters):
            asked.append(SimpleNamespace(user=user, card=card, filters=filters))
            result = results[card.title]
            if isinstance(result, Exception):
                raise result
            measures = [
                {
                    "label": i18n.t(f"dashboards.count.{card.spec['source']}") if measure["fn"] == "count" else "Cost",
                    "unit": None,
                }
                for measure in card.spec["measures"]
            ]
            return {"groups": [], "measures": measures, **result}

        monkeypatch.setattr(dashboard_pdf, "_compute", card_data)
        return asked

    return give


@pytest.fixture
def org(workspace, make_user):
    """Sara's dashboard Sales, which the team Networks may view: Lina reads Arabic, Adam English. Dana may not."""
    people = {
        name: make_user(f"{name.lower()}@example.com", display_name=name, language=language)
        for name, language in (("Sara", "en"), ("Lina", "ar"), ("Adam", "en"), ("Dana", "en"))
    }
    with changes.change(workspace.owner) as ch:
        networks = teams.create(ch, name_en="Networks")
        for name in ("Lina", "Adam"):
            teams.add_member(ch, networks, people[name])
    call = {name: caller(user) for name, user in people.items()}
    sales = call["Sara"]("POST", "dashboards/", {"name": {"en": "Sales", "ar": "المبيعات"}}).json()
    sharing = {"view": [{"kind": "team", "id": str(networks.id)}], "edit": []}
    assert call["Sara"]("PATCH", f"dashboards/{sales['id']}/", {"sharing": sharing}).status_code == 200
    org = SimpleNamespace(call=call, sales=sales["id"], **people)
    org.pdf = lambda name, query="": call[name]("GET", f"dashboards/{org.sales}/pdf/{query}")
    org.add = lambda title, kind, spec, layout: call["Sara"](
        "POST",
        f"dashboards/{org.sales}/cards/",
        {"kind": kind, "title": title, "spec": spec, "layout": dict(zip("xywh", layout, strict=True))},
    )
    return org


def widgets(model):
    return [widget for band in model["rows"] for widget in band["widgets"]]


def test_who_may_view_it_gets_the_file_and_nobody_else_learns_it_exists(org, live):
    for name in ("Sara", "Lina"):
        answer = org.pdf(name)
        assert (answer.status_code, answer.content, answer["Content-Type"]) == (200, PDF, "application/pdf")
        assert answer["Cache-Control"] == "no-store"
    day = datetime.now(ZoneInfo("UTC")).date().isoformat()
    assert org.pdf("Sara")["Content-Disposition"] == f'attachment; filename="Sales {day}.pdf"'
    there, nowhere = org.pdf("Dana"), org.call["Dana"]("GET", f"dashboards/{uuid.uuid4()}/pdf/")
    assert (there.status_code, there.content) == (nowhere.status_code, nowhere.content)
    assert refusal(there) == (404, "not_found")
    assert len(live.sent) == 3


def test_the_model_goes_to_the_live_server_with_the_shared_secret(org, live):
    org.pdf("Sara")
    sent = live.sent[0]
    assert sent.url == "http://live.test/live/pz/pdf-render"
    assert sent.headers == {"Content-Type": dashboard_pdf.REPORT_TYPE, "live-server-secret-key": "shared-secret"}
    assert sent.timeout == 30
    model = sent.model
    assert {key: model[key] for key in ("version", "locale", "direction", "page", "title", "subtitle", "notes")} == {
        "version": 1,
        "locale": "en",
        "direction": "ltr",
        "page": {"size": "A4", "orientation": "landscape"},
        "title": "Sales",
        "subtitle": None,
        "notes": [],
    }
    # Without a logo of the organization it is the product's own.
    own = f"data:image/png;base64,{base64.b64encode(branding.OWN_MARK.read_bytes()).decode()}"
    assert model["brand"] == {"name": "ProjectZero", "color": "#0B6B6B", "logo": own}
    assert model["page_label"] == "Page {page} of {pages}"
    assert [line["label"] for line in model["meta"]] == ["Data read at", "Filters"]
    assert model["meta"][1]["value"] == "None"
    assert model["rows"] == []


def test_widgets_keep_their_order_and_widths_in_bands(org, live):
    """Side by side while they fit in the twelve columns; stacked widgets come one after another."""
    text = {"text": "Hello"}
    for title, layout in (
        ("wide", (0, 0, 12, 2)),
        ("right", (6, 2, 6, 4)),
        ("left", (0, 2, 6, 4)),
        ("tall", (0, 6, 8, 6)),
        ("beside tall, upper", (8, 6, 4, 3)),
        ("beside tall, lower", (8, 9, 4, 3)),
    ):
        assert org.add(title, "text", text, layout).status_code == 201
    org.pdf("Sara")
    bands = [[(widget["title"], widget["width"]) for widget in band["widgets"]] for band in live.model["rows"]]
    assert bands == [
        [("wide", 12)],
        [("left", 6), ("right", 6)],
        [("tall", 8), ("beside tall, upper", 4)],
        [("beside tall, lower", 4)],
    ]


def test_a_viewer_with_no_items_sees_zero_in_the_pdf(org, live):
    org.add("Notes", "text", {"text": "First part.\n\nSecond part.\n\n"}, (0, 0, 6, 2))
    org.add("Open", "number", {"source": "work_items", "measures": COUNT}, (6, 0, 6, 2))
    org.pdf("Sara")
    notes, number = widgets(live.model)
    assert notes["body"] == {"kind": "text", "paragraphs": ["First part.", "Second part."]}
    assert number["body"] == {"kind": "number", "value": "0", "caption": "Number of tasks"}
    assert number["note"] == "Counts only what you can open."


def test_numbers_are_the_persons_own_with_the_filters_on_the_screen(org, live, numbers):
    org.add("Open", "number", {"source": "work_items", "measures": COUNT}, (0, 0, 4, 2))
    org.add(
        "By state",
        "bar",
        {"source": "work_items", "measures": COUNT, "group_by": {"key": "state__group"}},
        (4, 0, 8, 2),
    )
    asked = numbers(
        {
            "Open": {
                "computed_at": "2026-12-18T07:30:00+00:00",
                "total": {"values": [1234]},
                "scope_notice": True,
                "error": None,
            },
            "By state": {
                "computed_at": datetime(2026, 12, 18, 7, 45, tzinfo=UTC),
                "groups": [
                    {"key": "started", "label": "Started", "values": [3]},
                    {"key": "completed", "label": "Completed", "values": [2.5]},
                    {"key": None, "label": None, "values": [None]},
                ],
                "scope_notice": False,
                "error": None,
            },
        }
    )
    lina = org.Lina
    lina.user_timezone = "Asia/Riyadh"
    lina.save(update_fields=["user_timezone"])
    screen = {"and": [{"priority__in": "high"}, {"state_group__in": "started"}]}
    query = "?" + requests.models.RequestEncodingMixin._encode_params({"filters": json.dumps(screen)})
    assert org.pdf("Lina", query).status_code == 200
    assert {(each.user.id, each.card.title) for each in asked} == {(lina.id, "Open"), (lina.id, "By state")}
    assert all(each.filters == screen for each in asked)

    model = live.model
    assert (model["locale"], model["direction"], model["title"]) == ("ar", "rtl", "المبيعات")
    assert model["page_label"] == "الصفحة {page} من {pages}"
    # The earliest moment, on the clock of the person who asks.
    assert model["meta"] == [
        {"label": "وقت قراءة البيانات", "value": "2026-12-18 10:30"},
        {"label": "عوامل التصفية", "value": "عدد الشروط: 2"},
    ]
    number, bars = widgets(model)
    assert number["note"] == "تشمل الأعداد ما يمكنك فتحه فقط."
    assert number["body"] == {"kind": "number", "value": "1,234", "caption": "عدد المهام"}
    assert bars["note"] is None
    assert bars["body"] == {
        "kind": "bar",
        "series": [{"label": "عدد المهام"}],
        "groups": [
            {"label": "Started", "values": [3], "texts": ["3"]},
            {"label": "Completed", "values": [2.5], "texts": ["2.5"]},
            {"label": "بلا قيمة", "values": [0], "texts": ["–"]},
        ],
    }


def test_the_saved_filters_count_when_the_screen_sends_none(org, live):
    dashboard = Dashboard.objects.get(id=org.sales)
    dashboard.filters = {"and": [{"priority__in": "high"}]}
    dashboard.save(update_fields=["filters"])
    org.pdf("Sara")
    assert live.model["meta"][1] == {"label": "Filters", "value": "1 conditions"}


def test_each_kind_of_widget(org, live, numbers, workspace):
    cost = Field.objects.create(scope_type="organization", type="number", name_en="Cost", name_ar="التكلفة")
    measure = [{"fn": "sum", "key": f"customproperty_{cost.id}"}]
    by_state = {"key": "state_id"}
    org.add("Goal", "progress", {"source": "work_items", "measures": COUNT, "target": 40}, (0, 0, 3, 2))
    org.add("Share", "progress", {"source": "work_items", "measures": [*COUNT, *COUNT]}, (3, 0, 3, 2))
    org.add("Ratio", "line", {"source": "work_items", "measures": [*COUNT, *measure], "combine": "divide",
                              "group_by": {"key": "created_at", "bucket": "week"}}, (6, 0, 6, 2))  # fmt: skip
    org.add("Slices", "pie", {"source": "work_items", "measures": COUNT, "group_by": by_state}, (0, 2, 6, 2))
    org.add("Many slices", "pie", {"source": "work_items", "measures": COUNT, "group_by": by_state}, (0, 8, 6, 2))
    org.add("Costs", "table", {"source": "requests", "measures": [*COUNT, *measure], "group_by": {"key": "type"}},
            (6, 2, 6, 2))  # fmt: skip
    org.add("Many bars", "bar", {"source": "work_items", "measures": COUNT, "group_by": by_state}, (0, 4, 12, 2))
    org.add("Broken", "number", {"source": "work_items", "measures": COUNT}, (0, 6, 4, 2))
    org.add("Said", "number", {"source": "work_items", "measures": COUNT}, (4, 6, 4, 2))
    org.add("Failing", "number", {"source": "work_items", "measures": COUNT}, (8, 6, 4, 2))

    def groups(count, values=lambda number: [number]):
        return [{"key": str(number), "label": f"G{number}", "values": values(number)} for number in range(count)]

    numbers(
        {
            "Goal": {"total": {"values": [10]}},
            "Share": {"total": {"values": [3, 4]}},
            "Ratio": {
                "combined": {"op": "divide", "unit": None},
                "groups": [{"label": f"G{n}", "values": [n, 3], "combined": str(n / 3)} for n in range(2)],
            },
            "Slices": {"groups": groups(5)},
            "Many slices": {"groups": groups(15)},
            "Costs": {"groups": groups(60, lambda number: [number, number * 1000.5])},
            "Many bars": {"groups": groups(70)},
            "Broken": {"error": "too_slow", "groups": []},
            "Said": {"error": {"code": "x", "message": "Already in words."}, "groups": []},
            "Failing": RuntimeError("No result"),
        }
    )
    assert org.pdf("Sara").status_code == 200
    found = {widget["title"]: widget for widget in widgets(live.model)}

    assert found["Goal"]["body"] == {"kind": "progress", "ratio": 0.25, "value": "10 of 40"}
    assert found["Share"]["body"] == {"kind": "progress", "ratio": 0.75, "value": "3 of 4"}
    assert found["Ratio"]["body"]["series"] == [{"label": "Number of tasks divided by Cost"}]
    assert found["Ratio"]["body"]["groups"][1] == {"label": "G1", "values": [1 / 3], "texts": ["0.33"]}

    assert found["Slices"]["body"]["slices"][-1] == {"label": "G4", "value": 4, "text": "4"}
    # A circle of many parts cannot be read. The screen shows bars too.
    assert len(found["Many slices"]["body"]["groups"]) == 15

    table = found["Costs"]["body"]
    assert table["columns"] == [
        {"label": "Request type", "align": "start"},
        {"label": "Number of requests", "align": "end"},
        {"label": "Cost", "align": "end"},
    ]
    assert table["rows"][2] == ["G2", "2", "2,001"]
    assert len(table["rows"]) == 50
    assert table["more"] == "10 more rows are not shown. The dashboard shows all of them."

    bars = found["Many bars"]
    assert len(bars["body"]["groups"]) == 60
    assert bars["note"] == "Shows the first 60 of 70 groups."

    assert found["Broken"]["body"]["text"].startswith("The numbers of this widget took too long")
    assert found["Said"]["body"] == {"kind": "message", "text": "Already in words."}
    assert found["Failing"]["body"]["text"].startswith("The numbers of this widget could not be read")


def test_all_tables_together_keep_within_what_the_renderer_takes(org, live, numbers):
    spec = {"source": "work_items", "measures": COUNT, "group_by": {"key": "state_id"}}
    for number in range(5):
        org.add(f"T{number}", "table", spec, (0, number, 12, 1))
    rows = [{"label": str(row), "values": [row]} for row in range(60)]
    numbers({f"T{number}": {"groups": rows} for number in range(5)})
    org.pdf("Sara")
    shown = [len(widget["body"]["rows"]) for widget in widgets(live.model)]
    assert shown == [50, 50, 50, 50, 0]
    assert widgets(live.model)[4]["body"]["more"] == "60 more rows are not shown. The dashboard shows all of them."


def test_size_orientation_and_filters_are_checked(org, live):
    org.pdf("Sara", "?size=LETTER&orientation=portrait")
    assert live.model["page"] == {"size": "LETTER", "orientation": "portrait"}
    for query, field in (
        ("?size=A3", "size"),
        ("?orientation=sideways", "orientation"),
        ("?filters=not-json", "filters"),
        ("?filters=[1]", "filters"),
    ):
        answer = org.pdf("Sara", query)
        assert refusal(answer) == (422, "invalid"), query
        assert answer.json()["details"] == {"fields": {field: "invalid_choice" if field != "filters" else "invalid"}}
    assert len(live.sent) == 1


def test_the_brand_comes_from_the_branding(org, live, workspace, monkeypatch):
    """The light logo, read from storage, which is a stand-in here too."""
    branding.update(workspace.owner, {"product_name": "Northwind", "primary_color": "#1F6FEB"})
    monkeypatch.setattr(branding, "read_file", lambda asset: PNG)

    def logo(kind):
        brand = branding.current()
        brand.logo_light = FileAsset.objects.create(
            asset="logo", attributes={"type": kind}, size=len(PNG), entity_type=branding.ENTITY_TYPE
        )
        brand.save(update_fields=["logo_light"])
        org.pdf("Sara")
        return live.model["brand"]

    assert logo("image/png") == {
        "name": "Northwind",
        "color": "#1F6FEB",
        "logo": f"data:image/png;base64,{base64.b64encode(PNG).decode()}",
    }
    for kind in (branding.SVG, "image/webp"):
        assert logo(kind)["logo"] is None


@pytest.mark.parametrize(
    "failure",
    [
        requests.ConnectionError("refused"),
        requests.Timeout("slow"),
        SimpleNamespace(status_code=503, content=b'{"code":"too_slow"}', text='{"code":"too_slow"}'),
        SimpleNamespace(status_code=200, content=b"<html>", text="<html>"),
        "no address",
    ],
)
def test_when_the_live_server_cannot_make_it(org, live, settings, failure):
    if failure == "no address":
        settings.LIVE_URL = None
    elif isinstance(failure, Exception):
        live.failure = failure
    else:
        live.answer = failure
    answer = org.pdf("Sara")
    assert refusal(answer) == (502, "pdf_unavailable")
    assert answer.json()["message"] == "The PDF could not be made. Try again in a minute."
    assert not AuditEntry.objects.filter(action="dashboard.exported").exists()


def test_each_export_is_in_the_audit_log(org, live):
    org.pdf("Lina", "?size=LETTER")
    entry = AuditEntry.objects.get(action="dashboard.exported")
    assert (entry.actor_id, entry.target_type, entry.target_id) == (org.Lina.id, "dashboard", str(org.sales))
    assert entry.after == {"size": "LETTER", "orientation": "landscape"}


@pytest.mark.feature("dashboards")
def test_a_group_heading_needs_no_data(org, live, numbers):
    asked = numbers({})
    assert org.add("Summary", "group", {"members": []}, (0, 0, 12, 1)).status_code == 201
    assert org.pdf("Sara").status_code == 200
    assert not asked
    assert widgets(live.model) == [
        {"title": "Summary", "width": 12, "note": None, "body": {"kind": "text", "paragraphs": []}}
    ]


@pytest.mark.feature("dashboards")
def test_grouped_exports_resolve_text_for_each_viewer_with_their_scoped_results(org, live, workspace):
    project = Project.objects.create(name="Contracts", identifier="CON", workspace=workspace, network=0)
    state = State.objects.create(name="Todo", project=project, group="unstarted", default=True, color="#60646C")
    give(org.Sara, "manager", {"project": project.id})
    give(org.Adam, "editor", {"project": project.id})
    cost = Field.objects.create(scope_type="project", project=project, type="number", name_en="Private fee")
    FieldRole.objects.create(field=cost, role=roles.builtin("manager"), can_view=True)
    question = {"field_id": str(cost.id), "type": "number", "required": False, "options": [], "config": {}}
    for priority, fee in (("high", "1.5"), ("low", "22"), ("high", "4")):
        item = Issue.objects.create(name=priority, project=project, state=state, priority=priority)
        values.set(item.id, {str(cost.id): fee}, [question], check_required=False)

    count = {"source": "work_items", "measures": COUNT}
    average = count | {"measures": [{"fn": "avg", "key": f"customproperty_{cost.id}"}]}
    one = org.add("Total", "number", count, (0, 0, 6, 2)).json()["id"]
    two = org.add("Average", "number", average, (6, 0, 6, 2)).json()["id"]
    org.add("Fees", "group", {"members": [two, one]}, (0, 0, 6, 1))
    double = count | {"measures": COUNT + COUNT, "combine": "add", "group_by": {"key": "priority"}}
    chart = org.add("Twice", "bar", double, (0, 0, 4, 2)).json()["id"]
    org.add("Activity", "group", {"members": [chart]}, (0, 1, 12, 1))
    template = "{{dashboard}} {{viewer}} " + " / ".join("{{widget:" + key + "}}" for key in (one, two, chart))
    org.add("Notes", "text", {"text": template}, (0, 8, 4, 1))
    assert org.pdf("Sara").status_code == 200
    assert [[w["title"] for w in row["widgets"]] for row in live.model["rows"]] == [
        ["Notes"],
        ["Fees"],
        ["Total", "Average"],
        ["Activity"],
        ["Twice"],
    ]
    notes, _, total, mean, _, twice = widgets(live.model)
    assert notes["body"]["paragraphs"] == ["Sales Sara 3 / 9.17 / 6"]
    assert total["body"]["value"] == "3"
    assert mean["body"]["value"] == "9.17"
    assert mean["body"]["caption"] == "Average of Private fee"
    assert twice["body"]["groups"][0] == {"label": "High", "values": [4], "texts": ["4"], "color": "#C04614"}

    assert org.pdf("Adam").status_code == 200
    assert "Private fee" not in json.dumps(live.model)
    notes, _, total, mean, _, twice = widgets(live.model)
    assert notes["body"]["paragraphs"] == ["Sales Adam 3 / – / 6"]
    assert mean["body"]["kind"] == "message"
    assert org.pdf("Lina").status_code == 200
    assert widgets(live.model)[0]["body"]["paragraphs"] == ["المبيعات Lina 0 / – / 0"]
    assert org.call["Sara"]("GET", f"dashboards/{org.sales}/").json()["cards"][-1]["spec"] == {"text": template}

    saved = {"priority__in": "high"}
    Dashboard.objects.filter(id=org.sales).update(filters=saved)
    assert org.pdf("Sara").status_code == 200
    assert widgets(live.model)[0]["body"]["paragraphs"] == ["Sales Sara 2 / 2.75 / 4"]
    visit = {"priority__in": "low"}
    for screen in (visit, {"and": [saved, visit]}):
        query = "?" + requests.models.RequestEncodingMixin._encode_params({"filters": json.dumps(screen)})
        assert org.pdf("Sara", query).status_code == 200
        assert live.model["meta"][1]["value"] == "2 conditions"
        assert widgets(live.model)[0]["body"]["paragraphs"] == ["Sales Sara 0 / – / 0"]


@pytest.mark.feature("dashboards")
def test_text_uses_the_viewers_calendar_and_only_this_dashboards_data(org, live, numbers, monkeypatch):
    other = org.call["Sara"]("POST", "dashboards/", {"name": {"en": "Other"}, "starter": "work_items"}).json()
    foreign = other["cards"][0]["id"]
    count = {"source": "work_items", "measures": COUNT}
    widget = org.add("A", "number", count, (0, 1, 6, 2)).json()["id"]
    asked = numbers({"A": {"computed_at": "2026-12-21T20:30:00Z", "total": {"values": [1]}}})
    org.Lina.user_timezone = "Asia/Riyadh"
    org.Lina.save(update_fields=["user_timezone"])
    monkeypatch.setattr(dashboard_pdf.timezone, "now", lambda: datetime(2026, 12, 21, 23, 30, tzinfo=UTC))
    text = "{{today}} {{widget:" + widget.upper() + "}} {{widget:" + foreign + "}}"
    org.add("Text", "text", {"text": text}, (0, 0, 12, 1))
    assert org.pdf("Lina").status_code == 200
    assert len(asked) == 1
    assert widgets(live.model)[0]["body"]["paragraphs"] == ["22 ديسمبر 2026 1 –"]


@pytest.mark.feature("dashboards")
def test_the_table_heading_comes_from_the_viewers_visible_fields(org, live, workspace):
    project = Project.objects.create(name="Projects", identifier="PRI", workspace=workspace, network=0)
    give(org.Sara, "manager", {"project": project.id})
    give(org.Adam, "editor", {"project": project.id})
    field = Field.objects.create(scope_type="project", project=project, type="checkbox", name_en="Private criterion")
    FieldRole.objects.create(field=field, role=roles.builtin("manager"), can_view=True)
    grouping = {"key": f"customproperty_{field.id}"}
    body = {"source": "work_items", "measures": COUNT, "group_by": grouping}
    assert org.add("Review", "table", body, (0, 0, 6, 3)).status_code == 201
    assert org.pdf("Sara").status_code == 200
    assert widgets(live.model)[0]["body"]["columns"][0]["label"] == "Private criterion"
    assert org.pdf("Adam").status_code == 200
    assert widgets(live.model)[0]["body"]["kind"] == "message"
    assert "Private criterion" not in json.dumps(live.model)


def test_calendar_pdf_keeps_the_month_selected_for_each_widget(org, live, monkeypatch):
    from urllib.parse import urlencode

    calendar = org.add("Dates", "calendar", {"source": "work_items", "date_key": "target_date"}, (0, 0, 6, 4)).json()
    org.add("Tasks", "task_list", {"source": "work_items", "columns": ["name", "status"]}, (6, 0, 6, 4))
    org.add("Goal", "goal", {"source": "work_items", "measures": [{"fn": "count"}], "target": 20}, (0, 4, 6, 3))
    months = []
    compute = dashboard_pdf.cards.compute

    def observe(*args, **kwargs):
        if args[0] == "calendar":
            months.append(kwargs.get("month"))
        return compute(*args, **kwargs)

    monkeypatch.setattr(dashboard_pdf.cards, "compute", observe)
    for month, status in [("2028-02", 200), ("2028-13", 422)]:
        query = urlencode({"months": json.dumps({calendar["id"]: month})})
        assert org.pdf("Adam", "?" + query).status_code == status
    assert months == ["2028-02"]
    assert [item["body"]["kind"] for item in widgets(live.sent[0].model)] == ["table", "table", "progress"]


@pytest.mark.feature("dashboards")
def test_number_periods_use_organization_days_filters_and_viewer_scope_everywhere(org, live, workspace, monkeypatch):
    project = Project.objects.create(name="Comparisons", identifier="CMP", workspace=workspace, network=0)
    state = State.objects.create(name="Todo", project=project, group="unstarted", default=True, color="#60646C")
    give(org.Sara, "manager", {"project": project.id})
    settings = OrgSettings.get()
    settings.timezone = "Asia/Riyadh"
    settings.save(update_fields=["timezone"])
    # December 15 locally. 21:00 UTC marks the first minute of the following date.
    monkeypatch.setattr("projectzero.ins.cards.timezone.now", lambda: datetime(2026, 12, 14, 21, 30, tzinfo=UTC))
    for name, day, hour in (
        ("Old", 1, 20),
        ("Previous", 8, 20),
        ("Current", 8, 21),
        ("Today", 14, 21),
        ("Future", 15, 21),
        ("Low", 10, 12),
    ):
        item = Issue.objects.create(
            name=name, project=project, state=state, priority="low" if name == "Low" else "high"
        )
        Issue.objects.filter(pk=item.id).update(created_at=datetime(2026, 12, day, hour, tzinfo=UTC))
    spec = {
        "source": "work_items",
        "measures": COUNT,
        "compare": {"date_key": "created_at", "days": 7},
        "filters": {"priority__in": "high"},
    }
    number = org.add("Recent", "number", spec, (0, 0, 6, 2)).json()["id"]
    card = f"dashboards/{org.sales}/cards/{number}/"
    call = org.call["Sara"]
    data = call("POST", card + "data/", {}).json()
    assert data["total"]["values"] == [2]
    periods = data["comparison"]
    assert periods["current"] == {"from": "2026-12-09", "to": "2026-12-15"}
    assert periods["previous"]["total"]["values"] == [1]
    assert periods["changes"] == [{"absolute": "1", "relative": "1.00000000"}]
    for key, expected in (("current", {"Current", "Today"}), ("previous", {"Previous"}), ("other", set())):
        params = {"group": {"key": key}}
        page = call("POST", card + "items/", params).json()
        assert {row["name"] for row in page["results"]} == expected
        assert not org.call["Adam"]("POST", card + "items/", params).json()["results"]
    for view in [
        org.call["Adam"]("POST", card + "data/", {}),
        call("POST", card + "data/", {"filters": {"priority__in": "low"}}),
    ]:
        hidden = view.json()
        assert hidden["total"]["values"] == hidden["comparison"]["previous"]["total"]["values"] == [0]
        assert hidden["comparison"]["changes"] == [{"absolute": "0", "relative": None}]
    csv = call("GET", card + "data.csv").content.decode("utf-8-sig")
    assert "2026-12-09 – 2026-12-15,2" in csv and "2026-12-02 – 2026-12-08,1" in csv
    assert "Percentage change,100.00%" in csv
    assert org.pdf("Sara").status_code == 200
    assert widgets(live.model)[0]["body"] == {
        "kind": "number",
        "value": "2",
        "caption": "Number of tasks",
        "change": "1 (100%) more than 2026-12-02 – 2026-12-08",
    }


def test_two_independent_numbers_keep_both_units_and_a_generated_heading(org, live):
    measures = [{"fn": "sum", "key": "logged_hours"}, {"fn": "count"}]
    org.add("", "number", {"source": "time_entries", "measures": measures}, (0, 0, 6, 2))
    org.pdf("Sara")
    [widget] = widgets(live.model)
    body = widget["body"]
    assert body["kind"] == "table"
    assert len(body["columns"]) == 2
    assert widget["title"] == "Logged time and time entries"
    assert body["rows"] == [["–", "0"]]
