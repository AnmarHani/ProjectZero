# SPDX-License-Identifier: AGPL-3.0-only

"""The single entry point for computing a dashboard card's numbers and its drill-down items.

Neither `compute` nor `items_queryset` accepts a queryset from its caller: both ask `projectzero.org.access.scoped.of`
for the viewer's own scoped queryset first.
"""

from datetime import UTC, date

import crum
from django.utils import timezone

from projectzero.core import i18n
from projectzero.core.errors import Invalid
from projectzero.core.models import OrgSettings
from projectzero.ins import comparison, compile, kinds_more, lens, planning, source_history, sources, spec
from projectzero.org.access import scoped
from plane.db.models import Profile


def compute(kind, card_spec, viewer_id, *filter_trees, month=None, choice=lens.NOTHING):
    """Compute a card for `viewer_id` with its own filters plus any extra `*filter_trees` (dashboard, visit), and what
    was chosen in the bar above the dashboard.

    Card-level problems return a `Result` dict with `error` set and no numbers (`field_unavailable`,
    `mixed_currencies`, `too_slow`, `bad_spec`).
    """
    now = timezone.now()
    locale = _locale_for(viewer_id)

    try:
        checked = _check_spec(kind, card_spec)
        narrowed = _narrow(kind, checked, viewer_id, filter_trees, choice, now)
    except compile.CardProblem as problem:
        return _error_result(now, kind, problem.code, locale)
    trees, window = narrowed.trees, narrowed.window

    source = sources.get(checked["source"])
    if source is None:
        return _error_result(now, kind, "bad_spec", locale)
    if not sources.is_given(source.name):
        return _error_result(now, kind, "area_not_given", locale)

    notice = source.scope_notice(trees, viewer_id)
    try:
        plan = compile.compile_plan(kind, kinds_more.calculation(kind, checked), source, viewer_id, locale, now)
        scoped_rows = scoped.of(source.name, viewer_id)
        history = _coverage(checked, locale, now, month, window)
        by_date = None if kind in spec.PLANNING else window
        result = compile.execute(
            scoped_rows, plan, trees, scope_notice=notice, options=checked, month=month, window=by_date
        )
        if kind in spec.PLANNING:
            items, _ = compile.apply_filters(scoped_rows, source, trees)
            result |= planning.compute(kind, items, plan, checked, window)
        if narrowed.skipped:
            result["skipped"] = narrowed.skipped
        if source.name == "availability":
            from projectzero.ins import source_availability

            first, last = source_availability.period(now)
            result["report_note"] = i18n.t(
                "dashboards.availability.period", locale, start=first.isoformat(), end=last.isoformat()
            )
        if history:
            source_history.display_history(result, checked, history, [*trees, *_days(window)], now)
        return result
    except KeyError:
        return _error_result(now, kind, "bad_spec", locale, scope_notice=notice)
    except compile.CardProblem as problem:
        return _error_result(now, kind, problem.code, locale, scope_notice=notice)


def items_queryset(kind, card_spec, viewer_id, *trees, group=None, empty=False, choice=lens.NOTHING):
    """The exact scoped rows behind a card (or one clicked group of it), for drill-down."""
    now = timezone.now()
    locale = _locale_for(viewer_id)
    try:
        checked = _check_spec(kind, card_spec)
        narrowed = _narrow(kind, checked, viewer_id, trees, choice, now)
        window, all_trees = narrowed.window, narrowed.trees
        history = _coverage(checked, locale, now, window=window)
        source = sources.get(checked["source"])
        if source is None:
            raise compile.CardProblem("bad_spec")
        if not sources.is_given(source.name):
            raise compile.CardProblem("area_not_given")
        plan = compile.compile_plan(kind, kinds_more.calculation(kind, checked), source, viewer_id, locale, now)
        scoped_rows = scoped.of(source.name, viewer_id)
        items_qs, ignored = compile.apply_filters(scoped_rows, source, all_trees, currency=plan.currency)
        if history:
            if group and plan.group and plan.group.bucket == "day":
                try:
                    day = date.fromisoformat(str(group))
                except ValueError:
                    return items_qs.none()
                all_trees.append({plan.group.key: day.isoformat()})
            source_history.recorded_days(source.name, history, [*all_trees, *_days(window)], ignored, now)
    except (KeyError, compile.CardProblem) as problem:
        code = problem.code if isinstance(problem, compile.CardProblem) else "bad_spec"
        raise Invalid(code, message_key=f"dashboards.card_error.{code}") from None
    if kind in spec.PLANNING:
        return items_qs if group is None else planning.behind(kind, items_qs, plan, checked, group)
    if window:
        ends = window.before if group == "previous" else (window.first, window.last)
        items_qs = comparison.within(items_qs, plan, window.key, *ends) if ends else items_qs.none()
        # Only a number is asked for one of its two periods. Any other group is a part of what is shown.
        group = None if kind == "number" and group in ("current", "previous") else group
    grouped = compile.filter_group(items_qs, plan, group)
    if source.name == "request_ratings":
        # A star bucket alongside a named list would reveal who gave that score.
        if group is not None and plan.group and plan.group.key == "rating":
            return items_qs.none()
        # The drill lists eligible requests, with no score, comment or list of who did not answer.
        if empty or grouped.filter(service_score__isnull=False).count() < compile.MIN_RATINGS:
            raise Invalid("too_few_ratings", message_key="dashboards.card_error.too_few_ratings")
    return compile.filter_empty(grouped, plan) if empty else grouped


def _narrow(kind, checked, viewer_id, extra_trees, choice, now):
    trees = _collect_trees(checked["filters"], extra_trees)
    try:
        return lens.narrow(kind, checked, viewer_id, trees, choice, now)
    except (AttributeError, KeyError, TypeError):
        # A saved filter that is no tree. The engine says the same when no period is chosen.
        raise compile.CardProblem("bad_spec") from None


def _days(window):
    """The days of a window as a condition, for the calendar of what was recorded."""
    return [{f"{window.key}__range": [window.first.isoformat(), window.last.isoformat()]}] if window else []


def _coverage(checked, locale, now, month=None, window=None):
    if checked["source"] not in spec.HISTORY_SOURCES:
        return None
    history = source_history.coverage(locale)
    if not history:
        raise compile.CardProblem("history_unavailable")
    first = date.fromisoformat(history["first_day"])
    # A partial baseline makes a percentage misleading. Require two windows with full coverage.
    if window and (window.last < first or (window.before and window.before[0] <= first)):
        raise compile.CardProblem("history_unavailable")
    if month and "date_key" in checked:
        try:
            _, last = kinds_more.month_range(month, now)
        except ValueError:
            raise compile.CardProblem("bad_spec") from None
        if last < first:
            raise compile.CardProblem("history_unavailable")
    return history


def _check_spec(kind, card_spec):
    if kind in ("text", "group"):
        raise compile.CardProblem("bad_spec")
    try:
        return spec.check(kind, card_spec)
    except Invalid as error:
        raise compile.CardProblem("bad_spec") from error


def _collect_trees(card_filters, extra_trees):
    trees = [card_filters] if card_filters else []
    for each in extra_trees:
        if each is None:
            continue
        if spec.tree_problem(each) is not None:
            raise compile.CardProblem("bad_spec")
        if each:
            trees.append(each)
    return trees


def _locale_for(viewer_id):
    current = crum.get_current_user()
    if getattr(current, "is_authenticated", False) and current.id == viewer_id:
        return i18n.locale_of(current)
    lang = Profile.objects.filter(user=viewer_id).values_list("language", flat=True).first()
    return lang if lang in i18n.LOCALES else OrgSettings.get().default_locale


def _error_result(now, kind, code, locale, *, scope_notice=True):
    return {
        "computed_at": now.astimezone(UTC).isoformat().replace("+00:00", "Z"),
        "kind": kind,
        "measures": [],
        "combined": None,
        "groups": [],
        "total": None,
        "truncated": False,
        "scope_notice": scope_notice,
        "ignored": [],
        "error": {"code": code, "message": i18n.t(f"dashboards.card_error.{code}", locale)},
    }
