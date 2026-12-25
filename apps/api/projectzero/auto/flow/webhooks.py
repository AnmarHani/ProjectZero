# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""An address that starts a flow from outside. Whoever has it can start the flow, so only its managers see it."""

import hashlib
import re
import secrets
from datetime import timedelta

from django.db import transaction
from django.http import QueryDict
from django.utils import timezone

from projectzero.auto.flow import flows, outside, run, steps, triggers, values
from projectzero.auto.flow.steps import Field
from projectzero.auto.flow_models import FlowRun, Hook
from projectzero.auto.registry import Bad
from projectzero.core.errors import Invalid, NotFound, PzError
from plane.license.utils.encryption import decrypt_data, encrypt_data
from plane.utils.host import base_host

WEBHOOK = "webhook"
LARGEST = 256 * 1024
MOST_A_MINUTE = 60
# What else may be kept of a call: its headers and the values in its address.
MORE = 32 * 1024
_KEPT = re.compile(r"content-type|user-agent|x-[\w-]+")


def _hash(key):
    return hashlib.sha256(key.encode()).hexdigest()


@flows.on_draft
def keep(rule):
    """A webhook has its address as soon as it is drawn, and keeps it for as long as it is in the draft or live."""
    graphs = (rule.graph, rule.live and rule.live.graph)
    wanted = {node["id"] for graph in graphs if graph for node in graph["nodes"] if node["kind"] == WEBHOOK}
    rule.hooks.exclude(node__in=wanted).delete()
    for node in wanted.difference(rule.hooks.values_list("node", flat=True)):
        key = secrets.token_urlsafe(32)
        Hook.objects.create(rule=rule, node=node, key_hash=_hash(key), key=encrypt_data(key))


@flows.gives_addresses
def addresses(rule):
    host = base_host(None, is_app=True)
    return {row.node: f"{host}/api/pz/automation/hooks/{decrypt_data(row.key)}/" for row in rule.hooks.all()}


def read(request):
    """The body as data. Forms and JSON are read, and an empty body is an empty object."""
    if int(request.META.get("CONTENT_LENGTH") or 0) > LARGEST:
        raise _too_large()
    raw = request.read(LARGEST + 1)
    if len(raw) > LARGEST:
        raise _too_large()
    try:
        if request.content_type == "application/x-www-form-urlencoded":
            return _flat(QueryDict(raw, encoding="utf-8"))
        text = raw.decode("utf-8-sig")
        return values.read_json(text) if text.strip() else {}
    except (ValueError, Bad):
        raise Invalid("bad_body", message_key="flows.bad_body") from None


def _too_large():
    return PzError("body_too_large", 413, message_key="flows.body_too_large")


def _flat(form):
    found = {key: given if len(given) > 1 else given[0] for key, given in list(form.lists())[:200]}
    return values.storable(found)


def _headers(request, key):
    """Without what is a secret by its name. Some proxies add the address itself, with its key."""
    kept = {name.lower(): text[:500] for name, text in request.headers.items() if _KEPT.fullmatch(name.lower())}
    return dict(
        [(name, text) for name, text in kept.items() if not outside.SECRET_NAME.search(name) and key not in text][:20]
    )


def _called(key, *, lock=False):
    """`(rule, node, settings)` of an address. One that is not known and a flow that is off look the same."""
    hooks = Hook.objects.select_for_update(of=("self",)) if lock else Hook.objects
    hook = hooks.filter(key_hash=_hash(key)).first()
    rule = hook and triggers.live(WEBHOOK).filter(id=hook.rule_id).first()
    params = rule and dict(triggers.nodes(rule, WEBHOOK)).get(hook.node)
    if params is None:
        raise NotFound()
    recent = FlowRun.objects.filter(rule=rule, source=WEBHOOK, trigger_node=hook.node)
    if recent.filter(started_at__gt=timezone.now() - timedelta(minutes=1)).count() >= MOST_A_MINUTE:
        raise PzError("too_many_calls", 429, message_key="flows.too_many_calls")
    return rule, hook.node, params


def receive(key, request):
    """Begin a run for a call."""
    _called(key)
    # Read without a lock, because a caller can be slow, and only for an address that may start something.
    given = {"body": read(request), "headers": _headers(request, key), "query": _flat(request.GET)}
    with transaction.atomic():
        rule, node, params = _called(key, lock=True)
        kept = values.clip(given, values.MOST_DATA + MORE)
        begun = run.begin(rule.live, node, source=WEBHOOK, author=rule.author, input=kept)
    return {"run": begun.id, **({"answer": params["answer"]} if params["answer"] else {})}


def _try_out(user, params, given):
    return {"body": values.storable(given) if given is not None else {}, "headers": {}, "query": {}}


steps.register_trigger(
    WEBHOOK,
    icon="webhook",
    fields=(Field("answer", "text", most=500),),
    about="body",
    load=lambda ctx, event: event,
    example=_try_out,
    sample={"body": {"title": "New order"}, "headers": {"content-type": "application/json"}, "query": {}},
)
