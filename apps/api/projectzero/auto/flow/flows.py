# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Drafting, publishing, testing and starting flows. Publishing gives a flow the caller's identity."""

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from projectzero.auto import health, kinds, rules
from projectzero.auto.flow import classic, data, examples, run, scope, steps, texts, triggers
from projectzero.auto.flow import graph as graphs
from projectzero.auto.flow_models import FlowRun, Version
from projectzero.auto.models import Rule
from projectzero.auto.registry import Bad
from projectzero.core import by_token, i18n
from projectzero.core.errors import Conflict, Invalid, NotFound, PzError
from projectzero.core.permissions import DEPARTMENT, ORGANIZATION, PROJECT
from projectzero.org import service_accounts

EMPTY = {"nodes": [], "edges": []}
# With these a test would never end, or never begin.
BROKEN = ("cycle", "enters_loop", "too_deep", "into_trigger")

# Called with a rule whose draft or live version has changed. Triggers that need rows of their own keep them here.
_on_draft, _on_live, _addresses = [], [], []


def on_draft(fn):
    _on_draft.append(fn)
    return fn


def on_live(fn):
    _on_live.append(fn)
    return fn


def gives_addresses(fn):
    """`fn(rule)` gives `{node: address}`."""
    _addresses.append(fn)
    return fn


def place_of(value):
    """A project, a department, or None for the organization."""
    if value is None or value == {ORGANIZATION: True}:
        return {ORGANIZATION: True}
    return rules.place_of(value)


def draft_of(rule):
    return rule.graph if rule.graph is not None else classic.convert(rule)


def changed_at(rule):
    # The parts of a classic rule are what runs, and its draft is only the next life of it.
    return max(rule.drafted_at or rule.updated_at, rule.updated_at) if rule.is_classic else rule.drafted_at


def _seen(rule, given):
    """What runs or is replaced must be the draft that the person has in front of them. Somebody else's change would
    get their rights with it."""
    rules.check_seen(given, changed_at(rule))


def problems(graph, place, user):
    locale = i18n.locale_of(user)
    return [
        {"node": node, "field": field, "code": code, "message": texts.problem(code, locale)}
        for node, field, code in graphs.problems(graph, place, user.id)
    ]


def show(rule, user, found=None):
    graph, live = draft_of(rule), rule.live
    author = {"id": rule.author_id, "display_name": rule.author.display_name}
    by = live and {"id": live.author_id, "display_name": live.author.display_name}
    return {
        "id": rule.id,
        "name": rule.name,
        "description": rule.description,
        "place": rule.place,
        "state": rule.state,
        "stopped_because": rule.stopped_because,
        "author": author,
        "graph": graph,
        "classic": rule.is_classic,
        "published": live and {"number": live.number, "at": live.created_at, "by": by},
        "changed": (graph, rule.name) != (live.graph, live.name) if live else rule.graph is not None,
        "problems": problems(graph, rule.place, user) if found is None else found,
        # Such an address starts the automation for everybody who has it, so a program with a token is not told.
        "hooks": {}
        if by_token.current()
        else {node: address for fn in _addresses for node, address in fn(rule).items()},
        "can_edit": True,
        "updated_at": changed_at(rule),
    }


def _text(value, field, most, *, needed=False):
    if not isinstance(value, str) or len(value.strip()) > most or "\0" in value or needed and not value.strip():
        raise Bad("bad_text", field)
    return value.strip()


@transaction.atomic
def create(user, given):
    place = place_of(given.get("place"))
    rules.guard(user.id, place, lock=True)
    if rules.at(place).count() >= rules.LIMIT:
        raise Conflict("too_many_rules", message_key="automation.too_many_rules")
    locale, graph = i18n.locale_of(user), given.get("graph") or EMPTY
    name = given.get("name") or i18n.t("flows.new_flow", locale)
    if given.get("example"):
        example = examples.one(given["example"], locale)
        graph, name = example["graph"], given.get("name") or example["title"]
    rule = Rule.objects.create(
        project_id=place.get(PROJECT),
        department_id=place.get(DEPARTMENT),
        author=user,
        name=_text(name, "name", 255, needed=True),
        description=_text(given.get("description", ""), "description", 2000),
        trigger={},
        actions=[],
        graph=graphs.clean(graph),
        drafted_at=timezone.now(),
    )
    found = _drafted(rule, user)
    rules._log(rule, user, "created")
    return show(rule, user, found)


def _changed(listeners, rule):
    for fn in listeners:
        fn(rule)


def _drafted(rule, user):
    _changed(_on_draft, rule)
    found = problems(rule.graph, rule.place, user)
    if rule.problems != len(found):
        rule.problems = len(found)
        Rule.objects.filter(id=rule.id).update(problems=len(found))
    return found


@transaction.atomic
def save(user, rule_id, given):
    """Save the draft. What runs stays as it is."""
    rule = rules.one(user.id, rule_id, lock=True)
    _seen(rule, given)
    before, new = {"name": rule.name, "state": rule.state}, {}
    if "name" in given:
        new["name"] = _text(given["name"], "name", 255, needed=True)
    if "description" in given:
        new["description"] = _text(given["description"], "description", 2000)
    if "graph" in given:
        new["graph"] = graphs.clean(given["graph"])
    found = _draft(rule, new, user)
    if rule.name != before["name"]:
        rules._log(rule, user, "changed", before)
    return show(rule, user, found)


def _draft(rule, new, user):
    """`updated_at` stays, because events and jobs compare it with what is live."""
    new = {**new, "drafted_at": timezone.now()}
    for key, value in new.items():
        setattr(rule, key, value)
    Rule.objects.filter(id=rule.id).update(**new)
    return _drafted(rule, user) if "graph" in new else None


class HasProblems(PzError):
    def __init__(self, found):
        super().__init__("has_problems", 400, {"problems": found}, message_key="flows.has_problems")


@transaction.atomic
def publish(user, rule_id, given):
    """The draft becomes what runs, with the rights of whoever publishes it."""
    rule, state = rules.one(user.id, rule_id, lock=True), given.get("state", "on")
    _seen(rule, given)
    if state not in ("on", "off"):
        raise Bad("bad_value", "state")
    graph = draft_of(rule)
    if found := problems(graph, rule.place, user):
        raise HasProblems(found)
    before = {"name": rule.name, "state": rule.state}
    last = rule.versions.aggregate(last=Max("number"))["last"] or 0
    rule.live = Version.objects.create(rule=rule, number=last + 1, name=rule.name, graph=graph, author=user)
    read = graphs.Graph(graph)
    rule.starts = sorted({read.nodes[id]["kind"] for id in read.starts()})
    rule.graph, rule.author, rule.drafted_at = graph, user, timezone.now()
    # What it was as a classic rule is in the graph now.
    rule.trigger, rule.conditions, rule.actions = {}, {}, []
    rule.problems = 0
    _switch(rule, state)
    rules._log(rule, user, "changed", before)
    if before["state"] != state:
        rules._log(rule, user, "state_changed", before)
    return show(rule, user, [])


def _switch(rule, state):
    rule.state, rule.stopped_because = state, None if state == "on" else "by_hand"
    rule.consecutive_failures = 0
    rule.save()
    _changed(_on_draft, rule)
    _changed(_on_live, rule)


@transaction.atomic
def set_state(user, rule_id, state, given=None):
    rule = rules.one(user.id, rule_id, lock=True)
    if rule.is_classic:
        if state == "on":
            _seen(rule, given or {})
        return show(rules.save(user, {"state": state}, rule_id), user)
    if state not in ("on", "paused", "off"):
        raise Bad("bad_value", "state")
    if state == "on":
        if not rule.live:
            raise Conflict("not_published", message_key="flows.not_published")
        if not _author_may(rule):
            raise Conflict("needs_publishing", message_key="flows.needs_publishing")
        # The working days may have changed since it was published.
        if never := [each for each in problems(rule.live.graph, rule.place, user) if each["code"] == "never_starts"]:
            raise HasProblems(never)
    before = {"name": rule.name, "state": rule.state}
    _switch(rule, state)
    if before["state"] != state:
        rules._log(rule, user, "state_changed", before)
    return show(rule, user)


@service_accounts.on_resume
def _start_again(account, viewer):
    """With the checks of `set_state`. What does not pass them needs a new owner, as when a person has left."""
    left = []
    stopped = Rule.objects.filter(author=account, state="paused", stopped_because=service_accounts.PAUSED)
    for rule in stopped.select_related("author", "live").order_by("id"):
        try:
            set_state(account, rule.id, "on", {"updated_at": changed_at(rule).isoformat()})
        except (PzError, Bad):
            health.pause_for_owner(rule)
            left.append({"kind": "automation", **_shown_to(viewer, rule)})
    return left


def _shown_to(viewer, rule):
    try:
        rules.one(viewer.id, rule.id)
    except NotFound:
        return {"id": None, "name": None}
    return {"id": rule.id, "name": rule.name}


@service_accounts.register_owned("automations")
def _own(account_id):
    """What its runs worked on is shown to it alone."""
    return FlowRun.objects.filter(author=account_id).exists()


def _author_may(rule):
    try:
        rules.guard(rule.author_id, rule.place)
    except PzError:
        return False
    return rule.author.is_active


def versions(rule):
    rows = rule.versions.filter(number__isnull=False).select_related("author").order_by("-number")
    return [
        {
            "number": row.number,
            "at": row.created_at,
            "by": {"id": row.author_id, "display_name": row.author.display_name},
            "live": row.id == rule.live_id,
        }
        for row in rows[:200]
    ]


@transaction.atomic
def restore(user, rule_id, number, given):
    """An earlier version becomes the draft."""
    rule = rules.one(user.id, rule_id, lock=True)
    _seen(rule, given)
    version = rule.versions.filter(number=number).first()
    if not version or not rules.shows_nothing_hidden(user.id, [version.graph], {}):
        raise NotFound()
    return show(rule, user, _draft(rule, {"graph": version.graph}, user))


# Starting one by hand.


@transaction.atomic
def test(user, rule_id, given):
    """Run the draft as the caller. Without `preview: false` nothing is changed and nobody is told."""
    rule = rules.one(user.id, rule_id, lock=True)
    _seen(rule, given)
    graph, preview = draft_of(rule), given.get("preview", True)
    read = graphs.Graph(graph)
    if broken := [each for each in problems(graph, rule.place, user) if each["code"] in BROKEN]:
        raise HasProblems(broken)
    trigger, until = given.get("trigger"), given.get("until")
    if trigger is None:
        trigger = next(iter(read.triggers()), None)
    if trigger not in read.triggers():
        raise Bad("no_trigger", "trigger")
    if not isinstance(preview, bool) or until is not None and until not in read.reach(trigger):
        raise Bad("bad_value", "until" if isinstance(preview, bool) else "preview")
    spec, node = read.specs[trigger], read.nodes[trigger]
    issue_id, event = None, {}
    if spec.about in ("task", "request"):
        issue_id = _item(user, rule.place, spec.about, given.get("item"))
    elif spec.example:
        event = spec.example(user, node["params"], given.get("input"))
    version = _tested(rule, graph, user)
    more = {"preview": preview, "until": until, "event": event, "issue_id": issue_id}
    return run.begin(version, trigger, source="test", author=user, **more)


def _tested(rule, graph, user):
    """A version of its own for a draft, and the same one while the draft stays the same."""
    last = rule.versions.filter(number=None).order_by("-created_at").first()
    for version in (rule.live, last):
        if version and (version.graph, version.name) == (graph, rule.name):
            return version
    return Version.objects.create(rule=rule, name=rule.name, graph=graph, author=user)


def _item(user, place, about, value):
    if value not in (None, "") and about == "task":
        task = next(iter(data.tasks(user, [data.task_id(user, value)])), None)
        if task and scope.uuid_of(task["project"]) in scope.projects(user.id, place):
            return task["id"]
    if value not in (None, "") and about == "request":
        request = next(iter(data.requests(user, [scope.uuid_of(value)])), None)
        if request and scope.uuid_of(request["department"]) in scope.departments(user.id, place):
            return request["id"]
    raise Invalid("choose_an_item", message_key="flows.choose_an_item")


def recent(user, rule, trigger):
    """Items that a test of this trigger could use, the newest first."""
    read = graphs.Graph(draft_of(rule))
    if trigger not in read.triggers():
        raise Bad("no_trigger", "trigger")
    spec, node = read.specs[trigger], read.nodes[trigger]
    params = steps.params_of(spec, node, rule.place)
    if spec.about == "request":
        return data.recent_requests(user, rule.place, params)
    if spec.about != "task":
        return []
    where = [id for id in scope.projects(user.id, rule.place) if scope.covers(params.get("where"), (PROJECT, id))]
    rows = triggers.project_items().filter(project__in=where)
    if (key := params.get("key")) in kinds.DATES:
        rows = rows.exclude(**{key: None})
    ids = rows.order_by("-created_at" if spec.kind == "task_created" else "-updated_at").values_list("id", flat=True)
    return [{key: task[key] for key in ("id", "code", "title")} for task in data.tasks(user, ids[:10])]


@transaction.atomic
def start(user, rule_id, given):
    """By hand, with what the person filled in. It has the rights of the author, as always."""
    rule = rules.one(user.id, rule_id, lock=True)
    ways = dict(triggers.nodes(rule, "manual")) if rule.live and rule.state == "on" else {}
    trigger = given.get("trigger") or next(iter(ways), None)
    if trigger not in ways:
        raise Conflict("not_by_hand", message_key="flows.not_by_hand")
    inputs = triggers.read_inputs(ways[trigger]["inputs"], given.get("input"))
    event = {"inputs": inputs, "by": str(user.id)}
    return run.begin(rule.live, trigger, source="manual", author=rule.author, event=event)


def again(user, run_id):
    """The same start once more, with the version that is live now."""
    old = one_run(user, run_id)
    if old.author_id != user.id or old.source != "test" and old.rule.author_id != user.id:
        raise NotFound()
    more = {"event": old.event, "issue_id": old.issue_id, "input": old.input}
    if old.source == "test":
        return run.begin(
            old.version, old.trigger_node, source="test", author=user, preview=old.preview, until=old.until, **more
        )
    live = old.rule.live
    if old.rule.state != "on" or not live or old.trigger_node not in graphs.Graph(live.graph).starts():
        raise Conflict("not_live", message_key="flows.not_live")
    return run.begin(live, old.trigger_node, source=old.source, author=user, **more)


def one_run(user, run_id):
    """One that did not start yet is not in any list, so only the person who asked for it has its ID."""
    found = FlowRun.objects.select_related("rule__live", "rule__author", "author", "version").filter(id=run_id).first()
    if not found:
        raise NotFound()
    rules.one(user.id, found.rule_id)
    return found
