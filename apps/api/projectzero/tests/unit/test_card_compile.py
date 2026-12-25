# SPDX-License-Identifier: AGPL-3.0-only

"""Unit tests for the card compiler: calculations, multi-value, money, timezones, types and timeouts."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from projectzero.core.models import OrgSettings
from projectzero.ins import cards, compile
from projectzero.items import values
from projectzero.items.field_models import Field, FieldOption
from projectzero.tests.give import give
from plane.db.models import Issue, IssueLabel, Label, Project, State

pytestmark = [pytest.mark.unit, pytest.mark.django_db, pytest.mark.feature("dashboards")]


def _set_val(issue, field, raw, options=()):
    q = {
        "field_id": str(field.id),
        "type": field.type,
        "required": False,
        "options": [{"id": str(o.id)} for o in options],
        "config": field.config,
    }
    values.set(issue.id, {str(field.id): raw}, [q], check_required=False)


@pytest.fixture
def env(workspace, make_user):
    proj = Project.objects.create(name="Alpha", identifier="ALP", workspace=workspace, network=0)
    todo = State.objects.create(name="Todo", project=proj, group="unstarted", default=True, color="#60646C")
    done = State.objects.create(name="Done", project=proj, group="completed", color="#46A758")
    sara = make_user("sara@example.com", display_name="Sara")
    give(sara, "manager", {"project": proj.id})
    return SimpleNamespace(proj=proj, todo=todo, done=done, sara=sara)


def test_six_calculations_over_number_field_with_empty_values(env):
    score = Field.objects.create(scope_type="project", project=env.proj, type="number", name_en="Score")
    key = f"customproperty_{score.id}"
    # Values: 10, 20, 40, 90, and two empty items -> count=6, empty=2, sum=160, avg=40, median=30, min=10, max=90.
    for idx, val in enumerate(["10", "20", "40", "90", None, None]):
        item = Issue.objects.create(name=f"I{idx}", project=env.proj, state=env.todo)
        if val is not None:
            _set_val(item, score, val)

    expected = {
        "count": (6, 0),
        "sum": ("160", 2),
        "avg": ("40", 2),
        "median": ("30", 2),
        "min": ("10", 2),
        "max": ("90", 2),
    }
    for fn, (want, empty) in expected.items():
        measure = {"fn": "count"} if fn == "count" else {"fn": fn, "key": key}
        res = cards.compute("number", {"source": "work_items", "measures": [measure]}, env.sara.id)
        assert res["error"] is None, fn
        assert res["groups"] == []
        assert res["total"]["values"] == [want], fn
        assert res["total"]["empty_count"] == empty, fn
        assert res["total"]["count"] == 6, fn


def test_builtin_measures_time_to_complete_and_age_days(env):
    now = datetime(2027, 3, 10, 12, 0, tzinfo=UTC)
    finished = Issue.objects.create(name="Finished", project=env.proj, state=env.done)
    Issue.objects.filter(pk=finished.pk).update(
        created_at=now - timedelta(hours=12),
        completed_at=now,
    )
    open_item = Issue.objects.create(name="Open", project=env.proj, state=env.todo)
    Issue.objects.filter(pk=open_item.pk).update(created_at=now - timedelta(days=5), completed_at=None)

    with patch("projectzero.ins.cards.timezone.now", return_value=now):
        ttc = cards.compute(
            "number",
            {"source": "work_items", "measures": [{"fn": "avg", "key": "time_to_complete_hours"}]},
            env.sara.id,
        )
        age = cards.compute(
            "number",
            {"source": "work_items", "measures": [{"fn": "avg", "key": "age_days"}]},
            env.sara.id,
        )
    assert ttc["error"] is None
    assert ttc["measures"][0]["unit"] == "hours"
    assert ttc["total"]["values"] == ["12"]
    assert ttc["total"]["empty_count"] == 1

    assert age["error"] is None
    assert age["measures"][0]["unit"] == "days"
    assert age["total"]["values"] == ["5"]
    assert age["total"]["empty_count"] == 1


def test_multivalue_grouping_and_multivalue_filter_never_double_count(env):
    score = Field.objects.create(scope_type="project", project=env.proj, type="number", name_en="Score")
    tags = Field.objects.create(scope_type="project", project=env.proj, type="labels", name_en="Tags")
    opt_a = FieldOption.objects.create(field=tags, name_en="TagA", color="#111111", position=0)
    opt_b = FieldOption.objects.create(field=tags, name_en="TagB", color="#222222", position=1)

    lbl1 = Label.objects.create(name="L1", project=env.proj, workspace=env.proj.workspace, color="#FF0000")
    lbl2 = Label.objects.create(name="L2", project=env.proj, workspace=env.proj.workspace, color="#00FF00")

    item = Issue.objects.create(name="Multi", project=env.proj, state=env.todo)
    IssueLabel.objects.create(issue=item, label=lbl1, project=env.proj, workspace=env.proj.workspace)
    IssueLabel.objects.create(issue=item, label=lbl2, project=env.proj, workspace=env.proj.workspace)
    _set_val(item, score, "10")
    _set_val(item, tags, [str(opt_a.id), str(opt_b.id)], [opt_a, opt_b])

    # Built-in labels__id grouping: both groups show 10, total shows 10.
    by_label = cards.compute(
        "bar",
        {
            "source": "work_items",
            "measures": [{"fn": "sum", "key": f"customproperty_{score.id}"}],
            "group_by": {"key": "labels__id"},
            "filters": {"label_id__in": f"{lbl1.id},{lbl2.id}"},
        },
        env.sara.id,
    )
    assert by_label["error"] is None
    assert by_label["total"]["values"] == ["10"]
    assert by_label["total"]["count"] == 1
    assert {g["label"]: (g["values"], g["color"]) for g in by_label["groups"]} == {
        "L1": (["10"], "#FF0000"),
        "L2": (["10"], "#00FF00"),
    }

    # Custom labels field grouping: both options show 10, total shows 10.
    by_tag = cards.compute(
        "bar",
        {
            "source": "work_items",
            "measures": [{"fn": "sum", "key": f"customproperty_{score.id}"}],
            "group_by": {"key": f"customproperty_{tags.id}"},
        },
        env.sara.id,
    )
    assert by_tag["error"] is None
    assert by_tag["total"]["values"] == ["10"]
    assert {g["label"]: (g["values"], g["color"]) for g in by_tag["groups"]} == {
        "TagA": (["10"], "#111111"),
        "TagB": (["10"], "#222222"),
    }


def test_two_measures_combine_and_null_or_zero_divisor_and_progress(env):
    a_field = Field.objects.create(scope_type="project", project=env.proj, type="number", name_en="A")
    b_field = Field.objects.create(scope_type="project", project=env.proj, type="number", name_en="B")
    ka, kb = f"customproperty_{a_field.id}", f"customproperty_{b_field.id}"

    # Group high: A=10, B=4. Group low: A=10, B=0 (div by zero -> null). Group medium: A=10, B=None (missing -> null).
    for prio, va, vb in (("high", "10", "4"), ("low", "10", "0"), ("medium", "10", None)):
        item = Issue.objects.create(name=prio, project=env.proj, state=env.todo, priority=prio)
        _set_val(item, a_field, va)
        if vb is not None:
            _set_val(item, b_field, vb)

    for op, high_val, low_val, med_val in (
        ("add", "14", "10", None),
        ("subtract", "6", "10", None),
        ("multiply", "40", "0", None),
        ("divide", "2.5", None, None),
    ):
        res = cards.compute(
            "table",
            {
                "source": "work_items",
                "measures": [{"fn": "sum", "key": ka}, {"fn": "sum", "key": kb}],
                "combine": op,
                "group_by": {"key": "priority"},
            },
            env.sara.id,
        )
        assert res["error"] is None, op
        assert res["combined"] == {"op": op, "unit": None}
        by_key = {g["key"]: g["combined"] for g in res["groups"]}
        assert by_key == {"high": high_val, "low": low_val, "medium": med_val}, op

    # Progress card with target divides measure by target.
    prog = cards.compute(
        "progress",
        {"source": "work_items", "measures": [{"fn": "sum", "key": ka}], "target": 40},
        env.sara.id,
    )
    assert prog["error"] is None
    assert prog["combined"] == {"op": "divide", "unit": None}
    assert prog["total"]["values"] == ["30"]
    assert prog["total"]["combined"] == "0.75"


def test_money_rounding_currencies_and_refusals(env):
    kwd = Field.objects.create(
        scope_type="project", project=env.proj, type="money", name_en="KWD", config={"currency": "KWD"}
    )
    usd = Field.objects.create(
        scope_type="project", project=env.proj, type="money", name_en="USD", config={"currency": "USD"}
    )
    usd2 = Field.objects.create(
        scope_type="project", project=env.proj, type="money", name_en="USD2", config={"currency": "USD"}
    )
    jpy = Field.objects.create(
        scope_type="project", project=env.proj, type="money", name_en="JPY", config={"currency": "JPY"}
    )

    items = [Issue.objects.create(name=f"M{i}", project=env.proj, state=env.todo) for i in range(3)]
    for item, vk, vu, vu2, vj in zip(
        items,
        ["0.10", "0.10", "0.105"],  # sum=0.305, avg=0.101666... -> 0.102 (KWD, 3 dec)
        ["0.10", "0.10", "0.11"],  # sum=0.31, avg=0.103333... -> 0.10 (USD, 2 dec)
        ["0.10", "0.20", "0.32"],  # sum=0.62
        ["1", "1", "2"],  # sum=4, avg=1.333... -> 1 (JPY, 0 dec)
        strict=True,
    ):
        _set_val(item, kwd, vk)
        _set_val(item, usd, vu)
        _set_val(item, usd2, vu2)
        _set_val(item, jpy, vj)

    for fld, unit, want_sum, want_avg in (
        (kwd, "KWD", "0.305", "0.102"),
        (usd, "USD", "0.31", "0.10"),
        (jpy, "JPY", "4", "1"),
    ):
        res = cards.compute(
            "number",
            {
                "source": "work_items",
                "measures": [
                    {"fn": "sum", "key": f"customproperty_{fld.id}"},
                    {"fn": "avg", "key": f"customproperty_{fld.id}"},
                ],
            },
            env.sara.id,
        )
        assert res["error"] is None, unit
        assert [m["unit"] for m in res["measures"]] == [unit, unit]
        assert res["total"]["values"] == [want_sum, want_avg], unit

    # Half-up check (0.025 in USD rounds to 0.03, not 0.02).
    usd_half = Field.objects.create(
        scope_type="project", project=env.proj, type="money", name_en="Half", config={"currency": "USD"}
    )
    _set_val(items[0], usd_half, "0.02")
    _set_val(items[1], usd_half, "0.03")
    half = cards.compute(
        "number",
        {"source": "work_items", "measures": [{"fn": "avg", "key": f"customproperty_{usd_half.id}"}]},
        env.sara.id,
    )
    assert half["total"]["values"] == ["0.03"]
    assert half["total"]["empty_count"] == 1

    # Mixed currencies refused with mixed_currencies on add/subtract.
    for op in ("add", "subtract"):
        mixed = cards.compute(
            "number",
            {
                "source": "work_items",
                "measures": [
                    {"fn": "sum", "key": f"customproperty_{usd.id}"},
                    {"fn": "sum", "key": f"customproperty_{kwd.id}"},
                ],
                "combine": op,
            },
            env.sara.id,
        )
        assert mixed["error"]["code"] == "mixed_currencies"
        assert mixed["total"] is None

    # Divide of two same-currency money amounts is a plain number (unit=None).
    ratio = cards.compute(
        "number",
        {
            "source": "work_items",
            "measures": [
                {"fn": "sum", "key": f"customproperty_{usd.id}"},
                {"fn": "sum", "key": f"customproperty_{usd2.id}"},
            ],
            "combine": "divide",
        },
        env.sara.id,
    )
    assert ratio["error"] is None
    assert ratio["combined"] == {"op": "divide", "unit": None}
    assert ratio["total"]["combined"] == "0.5"

    # Multiply of two money amounts is refused as bad_spec.
    mult = cards.compute(
        "number",
        {
            "source": "work_items",
            "measures": [
                {"fn": "sum", "key": f"customproperty_{usd.id}"},
                {"fn": "sum", "key": f"customproperty_{usd2.id}"},
            ],
            "combine": "multiply",
        },
        env.sara.id,
    )
    assert mult["error"]["code"] == "bad_spec"


def test_timezones_week_starts_and_calendar_borders(env):
    org = OrgSettings.get()
    org.timezone = "Asia/Riyadh"
    org.week_starts = 0  # Monday
    org.save(update_fields=["timezone", "week_starts"])

    # Sunday 2027-01-03 22:30 UTC is Monday 2027-01-04 01:30 in Asia/Riyadh.
    sun_late = Issue.objects.create(name="SunLate", project=env.proj, state=env.todo)
    Issue.objects.filter(pk=sun_late.pk).update(created_at=datetime(2027, 1, 3, 22, 30, tzinfo=UTC))

    # Dec 31 2026 22:00 UTC is Jan 1 2027 01:00 in Asia/Riyadh (crosses month, quarter, and year borders!).
    year_border = Issue.objects.create(name="YearBorder", project=env.proj, state=env.todo)
    Issue.objects.filter(pk=year_border.pk).update(created_at=datetime(2026, 12, 31, 22, 0, tzinfo=UTC))

    # Mar 31 2027 22:00 UTC is Apr 1 2027 01:00 in Asia/Riyadh (crosses Q1->Q2 border).
    q_border = Issue.objects.create(name="QBorder", project=env.proj, state=env.todo)
    Issue.objects.filter(pk=q_border.pk).update(created_at=datetime(2027, 3, 31, 22, 0, tzinfo=UTC))

    def bucket_keys(bucket):
        res = cards.compute(
            "line",
            {
                "source": "work_items",
                "measures": [{"fn": "count"}],
                "group_by": {"key": "created_at", "bucket": bucket},
            },
            env.sara.id,
        )
        assert res["error"] is None
        # Weeks and months without a task are there as zeros.
        return [g["key"] for g in res["groups"] if g["values"] != [0]]

    assert bucket_keys("day") == ["2027-01-01", "2027-01-04", "2027-04-01"]
    # With week_starts=0 (Monday): Jan 1 2027 is Friday -> week starts Mon 2026-12-28; Jan 4 is Mon -> next week!
    assert bucket_keys("week") == ["2026-12-28", "2027-01-04", "2027-03-29"]
    assert bucket_keys("month") == ["2027-01-01", "2027-04-01"]
    assert bucket_keys("quarter") == ["2027-01-01", "2027-04-01"]
    assert bucket_keys("year") == ["2027-01-01"]

    # Switch org setting to Sunday start (week_starts=6):
    # Mon 2027-01-04 falls into the week starting Sunday 2027-01-03!
    # Fri 2027-01-01 falls into the week starting Sunday 2026-12-27!
    org.week_starts = 6
    org.save(update_fields=["week_starts"])
    assert bucket_keys("week") == ["2026-12-27", "2027-01-03", "2027-03-28"]

    # Plain DateField (start_date) is NOT shifted by timezone.
    Issue.objects.filter(pk=sun_late.pk).update(start_date=date(2027, 1, 3))
    by_start = cards.compute(
        "line",
        {
            "source": "work_items",
            "measures": [{"fn": "count"}],
            "group_by": {"key": "start_date", "bucket": "day"},
        },
        env.sara.id,
    )
    # A line with one day on it starts a week earlier, with zeros.
    assert [g["key"] for g in by_start["groups"] if g["values"] != [0]] == ["2027-01-03", None]
    assert by_start["groups"][0]["key"] == "2026-12-27"
    assert by_start["groups"][-1]["label"] == "No date"


def test_wrong_types_deleted_field_and_slow_query(env, monkeypatch):
    text_f = Field.objects.create(scope_type="project", project=env.proj, type="text", name_en="Note")
    drop_f = Field.objects.create(scope_type="project", project=env.proj, type="dropdown", name_en="Kind")
    date_f = Field.objects.create(scope_type="project", project=env.proj, type="date", name_en="When")
    num_f = Field.objects.create(scope_type="project", project=env.proj, type="number", name_en="Budget")
    num_id = num_f.id

    bad_specs = [
        ("number", {"source": "work_items", "measures": [{"fn": "sum", "key": f"customproperty_{text_f.id}"}]}),
        (
            "bar",
            {
                "source": "work_items",
                "measures": [{"fn": "count"}],
                "group_by": {"key": f"customproperty_{drop_f.id}", "bucket": "day"},
            },
        ),
        ("number", {"source": "work_items", "measures": [{"fn": "sum", "key": f"customproperty_{date_f.id}"}]}),
        (
            "bar",
            {
                "source": "work_items",
                "measures": [{"fn": "count"}],
                "group_by": {"key": f"customproperty_{date_f.id}"},
            },
        ),
    ]
    for kind, bad in bad_specs:
        res = cards.compute(kind, bad, env.sara.id)
        assert res["error"]["code"] == "bad_spec", bad
        assert res["total"] is None

    # Deleted measure field -> field_unavailable, never zero.
    num_f.delete()
    gone = cards.compute(
        "number",
        {"source": "work_items", "measures": [{"fn": "sum", "key": f"customproperty_{num_id}"}]},
        env.sara.id,
    )
    assert gone["error"] == {
        "code": "field_unavailable",
        "message": "A field this card uses is not available. Choose another field.",
    }
    assert gone["total"] is None

    # Slow query cancelled by PostgreSQL statement_timeout -> too_slow.
    Issue.objects.create(name="Slow", project=env.proj, state=env.todo)
    monkeypatch.setattr(compile, "STATEMENT_TIMEOUT_MS", 5)

    def slow_total(items_qs, _plan):
        from django.db import connection

        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_sleep(0.1)")
        return {"_count": 0}

    monkeypatch.setattr(compile, "_run_total", slow_total)
    slow = cards.compute("number", {"source": "work_items", "measures": [{"fn": "count"}]}, env.sara.id)
    assert slow["error"] == {
        "code": "too_slow",
        "message": "This card took too long. Narrow its filters.",
    }
    assert slow["total"] is None
    # Verify connection is clean and statement_timeout was rolled back / restored.
    assert Issue.objects.filter(project=env.proj).count() == 1


def test_deep_nesting_depth_5_with_100_conditions_computes_and_depth_6_is_bad_spec(env):
    Issue.objects.create(name="Deep", project=env.proj, state=env.todo, priority="high")
    # Depth 5 (1: and -> 2: or -> 3: and -> 4: or -> 5: leaf) with 100 leaf conditions.
    leaves = [{"priority": "high"} for _ in range(100)]
    depth_5 = {"and": [{"or": [{"and": [{"or": leaves}]}]}]}
    ok = cards.compute(
        "number",
        {"source": "work_items", "measures": [{"fn": "count"}], "filters": depth_5},
        env.sara.id,
    )
    assert ok["error"] is None
    assert ok["total"]["values"] == [1]

    # Depth 6 -> bad_spec.
    depth_6 = {"and": [{"or": [{"and": [{"or": [{"and": [{"priority": "high"}]}]}]}]}]}
    too_deep = cards.compute(
        "number",
        {"source": "work_items", "measures": [{"fn": "count"}], "filters": depth_6},
        env.sara.id,
    )
    assert too_deep["error"]["code"] == "bad_spec"
    assert too_deep["total"] is None


def test_truncation_at_50_groups_and_items_queryset_drilldown(env):
    base = date(2027, 1, 1)
    created = []
    for day_offset in range(55):
        item = Issue.objects.create(name=f"D{day_offset}", project=env.proj, state=env.todo)
        Issue.objects.filter(pk=item.pk).update(start_date=base + timedelta(days=day_offset))
        created.append(item)
    no_date = Issue.objects.create(name="NoDate", project=env.proj, state=env.todo)

    res = cards.compute(
        "line",
        {
            "source": "work_items",
            "measures": [{"fn": "count"}],
            "group_by": {"key": "start_date", "bucket": "day"},
            "sort": "label",
        },
        env.sara.id,
    )
    assert res["error"] is None
    assert res["truncated"] is True
    assert len(res["groups"]) == 50
    assert res["total"]["count"] == 56

    # Drill-down items_queryset matches both a specific bucket and the None group.
    spec_dict = {
        "source": "work_items",
        "measures": [{"fn": "count"}],
        "group_by": {"key": "start_date", "bucket": "day"},
    }
    day0 = list(cards.items_queryset("line", spec_dict, env.sara.id, group="2027-01-01").values_list("id", flat=True))
    assert day0 == [created[0].id]
    empty = list(cards.items_queryset("line", spec_dict, env.sara.id, group="None").values_list("id", flat=True))
    assert empty == [no_date.id]
    all_rows = cards.items_queryset("line", spec_dict, env.sara.id).count()
    assert all_rows == 56


def test_formula_measures_custom_and_builtin_groups_and_arabic_labels(env, make_user):
    from plane.db.models import Cycle, CycleIssue, Module, ModuleIssue, Profile

    ar_user = make_user("lina@example.com", display_name="Lina", language="ar")
    give(ar_user, "manager", {"project": env.proj.id})

    # Formula field returning money:USD (stored in value_number via values.write_results).
    formula_f = Field.objects.create(
        scope_type="project",
        project=env.proj,
        type="formula",
        name_en="Total cost",
        name_ar="إجمالي التكلفة",
        config={"source": "1", "result_type": "money:USD"},
    )
    check_f = Field.objects.create(scope_type="project", project=env.proj, type="checkbox", name_en="Approved")
    rate_f = Field.objects.create(scope_type="project", project=env.proj, type="rating", name_en="Stars")
    dt_f = Field.objects.create(scope_type="project", project=env.proj, type="datetime", name_en="Logged at")

    cycle = Cycle.objects.create(name="Sprint 1", project=env.proj, workspace=env.proj.workspace, owned_by=env.sara)
    module = Module.objects.create(name="Core", project=env.proj, workspace=env.proj.workspace)

    i1 = Issue.objects.create(name="One", project=env.proj, state=env.todo, priority="high")
    i2 = Issue.objects.create(name="Two", project=env.proj, state=env.done, priority="low")
    Issue.objects.filter(pk=i1.pk).update(created_by=env.sara)
    Issue.objects.filter(pk=i2.pk).update(created_by=ar_user)
    CycleIssue.objects.create(issue=i1, cycle=cycle, project=env.proj, workspace=env.proj.workspace)
    ModuleIssue.objects.create(issue=i1, module=module, project=env.proj, workspace=env.proj.workspace)
    values.write_results(i1.id, {str(formula_f.id): ("money", Decimal("12.50"), "")})
    values.write_results(i2.id, {str(formula_f.id): ("money", None, "div0")})
    _set_val(i1, check_f, True)
    _set_val(i1, rate_f, 5)
    _set_val(i1, dt_f, "2027-02-01T10:00:00Z")

    # Formula measure respects result_type currency and skips error rows into empty_count.
    form_res = cards.compute(
        "number",
        {"source": "work_items", "measures": [{"fn": "sum", "key": f"customproperty_{formula_f.id}"}]},
        ar_user.id,
    )
    assert form_res["error"] is None
    assert form_res["measures"][0]["unit"] == "USD"
    assert "إجمالي التكلفة" in form_res["measures"][0]["label"]
    assert form_res["total"]["values"] == ["12.50"]
    assert form_res["total"]["empty_count"] == 1

    # Custom checkbox, rating, datetime groups (with Arabic labels for ar_user).
    chk = cards.compute(
        "bar",
        {"source": "work_items", "measures": [{"fn": "count"}], "group_by": {"key": f"customproperty_{check_f.id}"}},
        ar_user.id,
    )
    assert {g["key"]: g["label"] for g in chk["groups"]} == {"true": "نعم", "false": "لا"}

    rat = cards.compute(
        "bar",
        {"source": "work_items", "measures": [{"fn": "count"}], "group_by": {"key": f"customproperty_{rate_f.id}"}},
        ar_user.id,
    )
    assert {g["key"]: g["label"] for g in rat["groups"]} == {"5": "5", None: "لا يوجد"}

    dt = cards.compute(
        "line",
        {
            "source": "work_items",
            "measures": [{"fn": "count"}],
            "group_by": {"key": f"customproperty_{dt_f.id}", "bucket": "month"},
        },
        env.sara.id,
    )
    assert [g["key"] for g in dt["groups"] if g["values"] != [0]] == ["2027-02-01", None]

    # Built-in cycle_id, issue_module__module_id, created_by, state_id, state__group.
    for key, expected_labels in (
        ("cycle_id", {"Sprint 1", "No cycle"}),
        ("issue_module__module_id", {"Core", "No module"}),
        ("created_by", {"Sara", "Lina"}),
        ("state_id", {"Todo", "Done"}),
        ("state__group", {"Unstarted", "Completed"}),
    ):
        res = cards.compute(
            "bar",
            {"source": "work_items", "measures": [{"fn": "count"}], "group_by": {"key": key}},
            env.sara.id,
        )
        assert res["error"] is None, key
        assert {g["label"] for g in res["groups"]} == expected_labels, key
    assert Profile.objects.filter(user=ar_user, language="ar").exists()
