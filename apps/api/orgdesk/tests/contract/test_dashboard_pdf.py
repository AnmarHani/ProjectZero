# SPDX-License-Identifier: AGPL-3.0-only

"""A dashboard as a PDF (TK-432). The live server is replaced by a stand-in that keeps the model it is sent."""

import base64
import json
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
import requests

from orgdesk.core import branding
from orgdesk.core.audit_models import AuditEntry
from orgdesk.ins import dashboard_pdf
from orgdesk.ins.dashboard_models import Dashboard
from orgdesk.items.field_models import Field
from orgdesk.org import changes, teams
from orgdesk.tests.desk import caller, refusal
from plane.db.models import FileAsset

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.fr("FR-20.12", "FR-20.18", "FR-20.19")]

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
def numbers():
    """What the widget results ticket will register. Undone after each test."""
    asked = []

    def give(results):
        def card_data(user, dashboard, card, filters):
            asked.append(SimpleNamespace(user=user, card=card, filters=filters))
            return results[card.title]

        dashboard_pdf.register_card_data(card_data)
        return asked

    yield give
    dashboard_pdf._source.clear()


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
    assert sent.url == "http://live.test/live/od/pdf-render"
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
    assert model["brand"] == {"name": "OrgDesk", "color": "#0B6B6B", "logo": None}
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


def test_until_the_numbers_are_registered_text_is_drawn_and_the_rest_says_so(org, live):
    org.add("Notes", "text", {"text": "First part.\n\nSecond part.\n\n"}, (0, 0, 6, 2))
    org.add("Open", "number", {"source": "work_items", "measures": COUNT}, (6, 0, 6, 2))
    org.pdf("Sara")
    notes, number = widgets(live.model)
    assert notes["body"] == {"kind": "text", "paragraphs": ["First part.", "Second part."]}
    assert number["body"]["kind"] == "message"
    assert "not available in the PDF yet" in number["body"]["text"]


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
                "groups": [{"key": None, "label": "", "values": [1234], "empty_count": 0}],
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
    assert number["note"] == "يعرض فقط العناصر التي يمكنك فتحها."
    assert number["body"] == {"kind": "number", "value": "1,234", "caption": "عدد عناصر العمل"}
    assert bars["note"] is None
    assert bars["body"] == {
        "kind": "bar",
        "series": [{"label": "عدد عناصر العمل"}],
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
            "Goal": {"groups": [{"label": "", "values": [10]}]},
            "Share": {"groups": [{"label": "", "values": [3, 4]}]},
            "Ratio": {"groups": groups(2, lambda number: [number / 3])},
            "Slices": {"groups": groups(15)},
            "Costs": {"groups": groups(60, lambda number: [number, number * 1000.5])},
            "Many bars": {"groups": groups(70)},
            "Broken": {"error": "too_slow", "groups": []},
            "Said": {"error": {"code": "x", "message": "Already in words."}, "groups": []},
            "Failing": None,
        }
    )
    real = dashboard_pdf._source[0]
    dashboard_pdf.register_card_data(lambda user, board, card, filters: 1 / 0 if card.title == "Failing" else real(
        user, board, card, filters))  # fmt: skip
    assert org.pdf("Sara").status_code == 200
    found = {widget["title"]: widget for widget in widgets(live.model)}

    assert found["Goal"]["body"] == {"kind": "progress", "ratio": 0.25, "value": "10 of 40"}
    assert found["Share"]["body"] == {"kind": "progress", "ratio": 0.75, "value": "3 of 4"}
    assert found["Ratio"]["body"]["series"] == [{"label": "Number of work items divided by Total of Cost"}]
    assert found["Ratio"]["body"]["groups"][1] == {"label": "G1", "values": [1 / 3], "texts": ["0.33"]}

    slices = found["Slices"]["body"]["slices"]
    assert len(slices) == 12
    assert slices[-1] == {"label": "Other", "value": sum(range(11, 15)), "text": str(sum(range(11, 15)))}

    table = found["Costs"]["body"]
    assert table["columns"] == [
        {"label": "Request type", "align": "start"},
        {"label": "Number of requests", "align": "end"},
        {"label": "Total of Cost", "align": "end"},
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
