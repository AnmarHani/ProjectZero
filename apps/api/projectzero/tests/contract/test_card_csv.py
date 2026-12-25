# SPDX-License-Identifier: AGPL-3.0-only

"""Contract tests for card CSV export `GET /api/pz/dashboards/{id}/cards/{card}/data.csv`."""

import csv
import io
import json
import uuid
from decimal import Decimal
from types import SimpleNamespace
from urllib.parse import quote

import pytest

from projectzero.ins import csv as card_csv
from projectzero.items import values
from projectzero.items.field_models import Field, FieldOption, FieldRole
from projectzero.org import roles
from projectzero.tests.desk import caller, refusal
from projectzero.tests.give import give
from plane.db.models import Issue, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("dashboards")]


def _set_val(issue, field, raw, options=()):
    q = {
        "field_id": str(field.id),
        "type": field.type,
        "required": False,
        "options": [{"id": str(o.id)} for o in options],
        "config": field.config,
    }
    values.set(issue.id, {str(field.id): raw}, [q], check_required=False)


def _parse_csv(raw_bytes):
    assert raw_bytes.startswith(b"\xef\xbb\xbf")
    text = raw_bytes.decode("utf-8-sig")
    return list(csv.reader(io.StringIO(text)))


@pytest.fixture
def env(workspace, make_user):
    proj = Project.objects.create(name="Finance", identifier="FIN", workspace=workspace, network=0)
    state = State.objects.create(name="Todo", project=proj, group="unstarted", default=True, color="#60646C")
    mona = make_user("mona@example.com", display_name="Mona", language="ar")
    omar = make_user("omar@example.com", display_name="Omar", language="en")
    dana = make_user("dana@example.com", display_name="Dana", language="en")
    give(mona, "manager", {"project": proj.id})
    give(omar, "editor", {"project": proj.id})

    kwd = Field.objects.create(
        scope_type="project", project=proj, type="money", name_en="Cost", name_ar="التكلفة", config={"currency": "KWD"}
    )
    qty = Field.objects.create(scope_type="project", project=proj, type="number", name_en="Qty", name_ar="الكمية")
    tag = Field.objects.create(scope_type="project", project=proj, type="dropdown", name_en="Tag", name_ar="الوسم")
    secret = Field.objects.create(scope_type="project", project=proj, type="number", name_en="Secret")
    FieldRole.objects.create(field=secret, role=roles.builtin("manager"), can_view=True)

    opt_names = ["=1+1", "+x", "-x", "@x", "تقنية المعلومات"]
    opts = [
        FieldOption.objects.create(field=tag, name_en=name, name_ar=name, position=idx)
        for idx, name in enumerate(opt_names)
    ]

    # Three rows with KWD amounts summing to 0.305, plus one empty row.
    for idx, (opt, amount, count) in enumerate(
        (
            (opts[0], "0.100", "2"),
            (opts[1], "0.100", "2"),
            (opts[2], "0.105", "1"),
            (opts[3], None, "1"),
            (opts[4], "1.000", "4"),
        )
    ):
        item = Issue.objects.create(name=f"I{idx}", project=proj, state=state)
        _set_val(item, tag, str(opt.id), [opt])
        _set_val(item, qty, count)
        if amount is not None:
            _set_val(item, kwd, amount)

    calls = {name: caller(u) for name, u in (("Mona", mona), ("Omar", omar), ("Dana", dana))}
    return SimpleNamespace(proj=proj, kwd=kwd, qty=qty, tag=tag, secret=secret, opts=opts, calls=calls, omar=omar)


def test_cell_helper_prefixes_formula_triggers_and_preserves_values():
    assert card_csv.cell(None) == ""
    assert card_csv.cell(0) == "0"
    assert card_csv.cell(Decimal("12.340")) == "12.340"
    assert card_csv.cell("الطلبات") == "الطلبات"
    for raw in ("=1+1", "+x", "-x", "@x", "\tx", "\rx"):
        assert card_csv.cell(raw) == f"'{raw}"


def test_csv_utf8_bom_arabic_formula_escaping_kwd_and_total_matches_data(env):
    board = env.calls["Mona"]("POST", "dashboards/", {"name": {"en": "Spend", "ar": "الإنفاق"}}).json()
    patched = env.calls["Mona"](
        "PATCH",
        f"dashboards/{board['id']}/",
        {"sharing": {"view": [{"kind": "person", "id": str(env.omar.id)}], "edit": []}},
    )
    assert patched.status_code == 200, patched.content
    card_spec = {
        "source": "work_items",
        "measures": [
            {"fn": "sum", "key": f"customproperty_{env.kwd.id}"},
            {"fn": "sum", "key": f"customproperty_{env.qty.id}"},
        ],
        "combine": "divide",
        "group_by": {"key": f"customproperty_{env.tag.id}"},
        "sort": "label",
    }
    card = env.calls["Mona"](
        "POST",
        f"dashboards/{board['id']}/cards/",
        {"kind": "table", "title": "Department Spend", "spec": card_spec, "layout": {"x": 0, "y": 0, "w": 6, "h": 4}},
    ).json()

    # English viewer CSV.
    csv_resp = env.calls["Omar"]("GET", f"dashboards/{board['id']}/cards/{card['id']}/data.csv")
    assert csv_resp.status_code == 200
    assert csv_resp["Content-Type"] == "text/csv; charset=utf-8"
    assert csv_resp["Content-Disposition"] == 'attachment; filename="Department Spend.csv"'
    assert csv_resp["Cache-Control"] == "no-store"

    parsed = _parse_csv(csv_resp.content)
    header, *body, total_row = parsed
    assert header[0] == "Group"
    assert "(KWD)" in header[1]
    assert header[-1] == "Without a value"

    # Compare formula-escaped labels and KWD 3-decimal amounts.
    by_label = {row[0]: row for row in body}
    assert by_label["'=1+1"][1] == "0.100"
    assert by_label["'+x"][1] == "0.100"
    assert by_label["'-x"][1] == "0.105"
    assert by_label["'@x"][1] == ""
    assert by_label["'@x"][-1] == "1"
    assert by_label["تقنية المعلومات"][1] == "1.000"

    # Total row equals `total` of `POST .../data/`.
    data = env.calls["Omar"]("POST", f"dashboards/{board['id']}/cards/{card['id']}/data/", {"filters": {}}).json()
    assert total_row == [
        "Total",
        *data["total"]["values"],
        data["total"]["combined"],
        str(data["total"]["empty_count"]),
    ]
    assert total_row[1] == "1.305"

    # Arabic viewer gets Arabic header/total and Arabic labels intact.
    ar_resp = env.calls["Mona"]("GET", f"dashboards/{board['id']}/cards/{card['id']}/data.csv")
    ar_rows = _parse_csv(ar_resp.content)
    assert ar_rows[0][0] == "المجموعة"
    assert "(KWD)" in ar_rows[0][1]
    assert ar_rows[0][-1] == "بلا قيمة"
    assert ar_rows[-1][0] == "الإجمالي"
    assert any(r[0] == "تقنية المعلومات" for r in ar_rows[1:-1])

    # Visit filter query parameter applies cleanly.
    filt = quote(json.dumps({"customproperty_" + str(env.kwd.id) + "__gte": "1"}))
    filtered_csv = env.calls["Omar"]("GET", f"dashboards/{board['id']}/cards/{card['id']}/data.csv?filters={filt}")
    assert filtered_csv.status_code == 200
    f_rows = _parse_csv(filtered_csv.content)
    assert f_rows[-1][1] == "1.000"


def test_csv_returns_409_on_card_error_422_on_bad_filter_and_404_when_hidden(env):
    board = env.calls["Mona"]("POST", "dashboards/", {"name": {"en": "Private", "ar": "خاص"}}).json()
    patched = env.calls["Mona"](
        "PATCH",
        f"dashboards/{board['id']}/",
        {"sharing": {"view": [{"kind": "person", "id": str(env.omar.id)}], "edit": []}},
    )
    assert patched.status_code == 200, patched.content
    secret_card = env.calls["Mona"](
        "POST",
        f"dashboards/{board['id']}/cards/",
        {
            "kind": "number",
            "title": "Secret",
            "spec": {"source": "work_items", "measures": [{"fn": "sum", "key": f"customproperty_{env.secret.id}"}]},
            "layout": {"x": 0, "y": 0, "w": 3, "h": 2},
        },
    ).json()

    # Card error -> 409 with that error, not an empty CSV file.
    err = env.calls["Omar"]("GET", f"dashboards/{board['id']}/cards/{secret_card['id']}/data.csv")
    assert refusal(err) == (409, "field_unavailable")
    assert "application/json" in err["Content-Type"]

    # Bad JSON filter -> 422.
    bad = env.calls["Mona"]("GET", f"dashboards/{board['id']}/cards/{secret_card['id']}/data.csv?filters=not-json")
    assert bad.status_code == 422

    # Private dashboard -> identical 404 body.
    there = env.calls["Dana"]("GET", f"dashboards/{board['id']}/cards/{secret_card['id']}/data.csv")
    nowhere = env.calls["Dana"]("GET", f"dashboards/{uuid.uuid4()}/cards/{secret_card['id']}/data.csv")
    assert (there.status_code, there.content) == (nowhere.status_code, nowhere.content)
    assert refusal(there) == (404, "not_found")
