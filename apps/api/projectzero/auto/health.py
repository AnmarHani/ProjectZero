# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Pause rules on ownership loss and prevent repeated failures from flooding the work queue."""

from django.db import connection, transaction

from projectzero.auto import rules
from projectzero.auto.flow_models import FlowRun
from projectzero.auto.models import Rule, Run
from projectzero.core import i18n, notify
from projectzero.core.errors import PzError
from projectzero.org import access, deactivation, service_accounts

LIMIT = 10
for kind in ("rule_stopped", "rule_needs_owner", "chain_stopped"):
    notify.register_kind(f"auto.{kind}", about_item=False, private=True)


def _readers(rule, recipients):
    # The notice includes the rule name. Apply the same visibility checks as the library.
    readers = []
    for user_id in recipients:
        try:
            rules.guard(user_id, rule.place)
        except PzError:
            continue
        if rules.visible(user_id, rule, {}):
            readers.append(user_id)
    return readers


def _managers(rule):
    return access.holders(rules.PERMISSIONS[next(iter(rule.place))], rule.place)


def _owners(rule):
    """The author. A service account reads no notices, so whoever looks after it hears of its rules, or the managers of
    the place when none of them may see the rule."""
    if not rule.author.is_bot:
        return [rule.author_id]
    return _readers(rule, service_accounts.keepers(rule.author_id)) or _managers(rule)


def _tell(rule, kind, recipients, *, error=None, text=None):
    readers = _readers(rule, recipients)
    if not readers:
        return
    params = {"rule": rule.name}
    if error:
        params["reason"] = _reason(error, i18n.locale_of(rule.author))
    notify.send(
        f"auto.{kind}",
        readers,
        place=rule.place,
        title_key="notices.auto_rule_title",
        text_key="notices.auto_" + (text or kind),
        params=params,
    )


def _reason(code, locale):
    from projectzero.auto.flow import texts  # The steps are registered after the rules.

    return texts.problem(code, locale)


def pause_for_owner(rule):
    waits = service_accounts.is_paused(rule.author_id)
    rule.state, rule.stopped_because = "paused", service_accounts.PAUSED if waits else "author_gone"
    rule.save(update_fields=["state", "stopped_because", "updated_at", "consecutive_failures"])
    _tell(rule, "rule_needs_owner", _managers(rule), text="rule_waits" if waits else None)


def is_first_stop(rule, chain_id, *, besides=None):
    """Parallel branches of one chain can reach the limit in several rules of the same owner. They are told once."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(hashtext('pz_auto_stop'), hashtext(%s))", [str(chain_id)])
    stopped = {"chain_id": chain_id, "rule__author_id": rule.author_id}
    return not (
        Run.objects.filter(outcome="stopped", **stopped).exists()
        or FlowRun.objects.filter(status=FlowRun.Status.STOPPED, **stopped).exclude(pk=besides).exists()
    )


def record(rule, outcome, error):
    if outcome == "stopped":
        _tell(rule, "chain_stopped", _owners(rule))
        return
    if outcome == "skipped":
        return
    if outcome == "done":
        if rule.consecutive_failures:
            Rule.objects.filter(pk=rule.pk).update(consecutive_failures=0)
        return
    rule.consecutive_failures += 1
    if error == "author_lost_access":
        pause_for_owner(rule)
    elif rule.consecutive_failures >= LIMIT:
        rule.state, rule.stopped_because = "off", "failures"
        rule.save(update_fields=["state", "stopped_because", "updated_at", "consecutive_failures"])
        _tell(rule, "rule_stopped", _owners(rule), error=error or "run_failed")
    else:
        Rule.objects.filter(pk=rule.pk).update(consecutive_failures=rule.consecutive_failures)


@deactivation.register_follow_up
@transaction.atomic
def pause_owned_rules(user_id):
    for rule in (
        Rule.objects.select_for_update(of=("self",))
        .filter(author_id=user_id, author__is_active=False, state="on")
        .order_by("id")
    ):
        pause_for_owner(rule)


def check_inactive_owners():
    # The local worker must not take unrelated org.person_left jobs from the general queue.
    rows = Rule.objects.filter(author__is_active=False, state="on")
    for user_id in rows.values_list("author_id", flat=True).distinct():
        pause_owned_rules(user_id)
