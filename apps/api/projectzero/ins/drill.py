# SPDX-License-Identifier: AGPL-3.0-only

"""Drill-down rows behind a dashboard card or one clicked group of it."""

from django.db import OperationalError
from django.utils import timezone

from projectzero.core import i18n
from projectzero.core.errors import Invalid
from projectzero.ins import cards, compile, kinds_more, lens, sources


def list_items(kind, card_spec, viewer_id, *filter_trees, group=None, cursor=0, per_page=50, choice=lens.NOTHING):
    """Return `{source, results, next_cursor, scope_notice}` (plus `error` with empty results on card problems)."""
    locale = cards._locale_for(viewer_id)
    now = timezone.now()
    source_name = card_spec.get("source") if isinstance(card_spec, dict) else None
    try:
        checked = cards._check_spec(kind, card_spec)
        source_name = checked["source"]
        all_trees = cards._narrow(kind, checked, viewer_id, filter_trees, choice, now).trees
    except compile.CardProblem as problem:
        return _error_page(source_name, problem.code, locale, scope_notice=True)

    source = sources.get(source_name)
    if source is None:
        return _error_page(source_name, "bad_spec", locale, scope_notice=True)

    notice = source.scope_notice(all_trees, viewer_id)
    group_key, only_empty = _parse_group(checked.get("group_by"), group)
    try:
        items_qs = cards.items_queryset(
            kind, card_spec, viewer_id, *filter_trees, group=group_key, empty=only_empty, choice=choice
        )
    except Invalid as error:
        return _error_page(source.name, error.code, locale, scope_notice=notice)

    ordering = kinds_more.list_order(source, checked["sort"]) if kind == "task_list" else source.order_by
    ordered = items_qs.order_by(*ordering)
    start = max(int(cursor), 0)
    end = start + per_page
    try:
        with compile._statement_timeout(compile.STATEMENT_TIMEOUT_MS):
            page_ids = list(ordered.values_list("pk", flat=True)[start : end + 1])
    except OperationalError as error:
        if compile._is_timeout(error):
            return _error_page(source.name, "too_slow", locale, scope_notice=notice)
        raise

    has_more = len(page_ids) > per_page
    shown_ids = page_ids[:per_page]
    if shown_ids:
        by_id = {row["id"]: row for row in source.format_rows(items_qs.filter(pk__in=shown_ids), viewer_id)}
        results = [by_id[pk] for pk in shown_ids if pk in by_id]
    else:
        results = []
    return {
        "source": source.name,
        "results": results,
        "next_cursor": str(end) if has_more else None,
        "scope_notice": notice,
        "error": None,
        "computed_at": compile._iso(now),
    }


def _parse_group(group_by, group):
    if group is None:
        return None, False
    only_empty = bool(group.get("empty"))
    raw_key = group.get("key")
    if group_by is None and raw_key is None and only_empty:
        return None, True
    return ("None" if raw_key is None else str(raw_key)), only_empty


def _error_page(source_name, code, locale, *, scope_notice):
    return {
        "source": source_name,
        "results": [],
        "next_cursor": None,
        "scope_notice": scope_notice,
        "error": {"code": code, "message": i18n.t(f"dashboards.card_error.{code}", locale)},
    }
