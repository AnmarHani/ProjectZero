# SPDX-License-Identifier: AGPL-3.0-only

"""The single entry point for computing a dashboard card's numbers and its drill-down items (FR-20, design 8.3).

Neither `compute` nor `items_queryset` accepts a queryset from its caller: both ask `orgdesk.org.access.scoped.of` for
the viewer's own scoped queryset first.
"""

from datetime import UTC

import crum
from django.utils import timezone

from orgdesk.core import i18n
from orgdesk.core.errors import Invalid
from orgdesk.core.models import OrgSettings
from orgdesk.ins import compile, sources, spec
from orgdesk.org.access import scoped
from plane.db.models import Profile


def compute(kind, card_spec, viewer_id, *filter_trees):
    """Compute a card for `viewer_id` with its own filters plus any extra `*filter_trees` (dashboard, visit).

    Card-level problems return a `Result` dict with `error` set and no numbers (`field_unavailable`,
    `mixed_currencies`, `too_slow`, `bad_spec`).
    """
    now = timezone.now()
    locale = _locale_for(viewer_id)

    try:
        checked = _check_spec(kind, card_spec)
        trees = _collect_trees(checked["filters"], filter_trees)
    except compile.CardProblem as problem:
        return _error_result(now, kind, problem.code, locale)

    source = sources.get(checked["source"])
    if source is None:
        return _error_result(now, kind, "bad_spec", locale)

    notice = source.scope_notice(trees, viewer_id)
    try:
        plan = compile.compile_plan(kind, checked, source, viewer_id, locale, now)
        scoped_rows = scoped.of(source.name, viewer_id)
        return compile.execute(scoped_rows, plan, trees, scope_notice=notice)
    except KeyError:
        return _error_result(now, kind, "bad_spec", locale, scope_notice=notice)
    except compile.CardProblem as problem:
        return _error_result(now, kind, problem.code, locale, scope_notice=notice)


def items_queryset(kind, card_spec, viewer_id, *trees, group=None, empty=False):
    """The exact scoped rows behind a card (or one clicked group of it), for drill-down (TK-303)."""
    now = timezone.now()
    locale = _locale_for(viewer_id)
    try:
        checked = _check_spec(kind, card_spec)
        all_trees = _collect_trees(checked["filters"], trees)
        source = sources.get(checked["source"])
        if source is None:
            raise compile.CardProblem("bad_spec")
        plan = compile.compile_plan(kind, checked, source, viewer_id, locale, now)
        scoped_rows = scoped.of(source.name, viewer_id)
        items_qs, _ = compile.apply_filters(scoped_rows, source, all_trees)
    except (KeyError, compile.CardProblem) as problem:
        code = problem.code if isinstance(problem, compile.CardProblem) else "bad_spec"
        raise Invalid(code, message_key=f"dashboards.card_error.{code}") from None
    grouped = compile.filter_group(items_qs, plan, group)
    return compile.filter_empty(grouped, plan) if empty else grouped


def _check_spec(kind, card_spec):
    if kind == "text":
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
