# SPDX-License-Identifier: AGPL-3.0-only

"""What people said, question by question, and the answers one by one.

Fewer than five answers to an anonymous form are not shown at all, only how many there are: whoever knows who has the
link could guess the rest. After that its answers and texts come in an order that says nothing about when they came, and
new ones appear five together: whoever compares the page before and after a single one would know when it came.
"""

import json
import statistics
from collections import Counter, defaultdict

from django.db.models import Avg, Count, Max, Min, Q, TextField
from django.db.models.fields.json import KeyTransform
from django.db.models.functions import Cast

from projectzero.core import i18n
from projectzero.core.errors import NotFound
from projectzero.forms import quiz, rules, sharing, texts
from projectzero.forms.definition import CHOICES, OF_A_PERSON, OTHER

FEWEST = 5
TEXTS_SHOWN = 100
BARS = 10
CHUNK = 2000
A_PAGE = 50


def answers_of(form):
    """Those that may be shown."""
    return form.answers.filter(held=False)


def is_hidden(form):
    return sharing.of(form)["anonymous"] and answers_of(form).count() < FEWEST


def let_go(form):
    """Show the anonymous answers that have waited, when what appears then is five or more. Inside the lock on the form.
    What is left at the end of a day `upkeep` shows on the next one, since the day of an answer is no secret."""
    waiting, shown = form.answers.filter(held=True), answers_of(form).count()
    if waiting.count() + (shown if shown < FEWEST else 0) >= FEWEST:
        waiting.update(held=False)


def definitions(form):
    """Of all versions, the newest first."""
    return list(form.versions.order_by("-number").values_list("definition", flat=True))


def of(form):
    """{"count", "waiting", "hidden", "first", "last", "seconds", "score", "questions": [...]}"""
    about = answers_of(form).aggregate(
        count=Count("id"), first=Min("day"), last=Max("day"), seconds=Avg("seconds", filter=Q(seconds__lt=6 * 3600))
    )
    count = form.answers.count()
    told = {"count": count, "waiting": count - about["count"], "hidden": is_hidden(form), "questions": []}
    if told["hidden"] or not about["count"]:
        return told
    locale = language(form)
    asked = texts.columns(definitions(form))
    found = defaultdict(list)
    # By the random ID, so that the texts of an anonymous form stand in no order.
    order = "id" if sharing.of(form)["anonymous"] else "-sent_at"
    scores = []
    rows = answers_of(form).order_by(order, "id").values_list("values", "score")
    for values, score in rows.iterator(chunk_size=CHUNK):
        if score is not None:
            scores.append(score)
        for id, value in values.items():
            found[id].append(value)
    names = texts.Names(value for item, _ in asked if item["type"] in OF_A_PERSON for value in found[item["id"]])
    told |= {
        "first": about["first"],
        "last": about["last"],
        "seconds": round(about["seconds"]) if about["seconds"] is not None else None,
        "score": _scores(form, scores),
        "questions": [
            {
                "id": item["id"],
                "type": item["type"],
                "title": item["title"],
                "asked": still,
                "answers": len(found[item["id"]]),
                **_of_question(item, found[item["id"]], locale, names),
            }
            for item, still in asked
            if still or found[item["id"]]
        ],
    }
    return told


def language(form):
    return (form.live.definition if form.live else form.draft)["language"]


def _list(value):
    return value if isinstance(value, list) else [value]


def _scores(form, scores):
    if not scores or not form.live:
        return None
    most = sum(
        item["points"]
        for item in form.live.definition["items"]
        if item.get("right") not in (None, []) and "points" in item
    )
    return {"average": round(statistics.fmean(scores), 1), "most": most, "bars": _bars(scores, 0, max(most, *scores))}


def _of_question(item, values, locale, names):
    kind = item["type"]
    if kind in CHOICES:
        return _choices(item, values)
    if kind == "yes_no":
        return {"bars": [{"key": key, "count": values.count(key)} for key in (True, False)]}
    if kind in ("scale", "stars"):
        return _scale(item, values)
    if kind == "number":
        return _numbers(values)
    if kind == "ranking":
        return _ranking(item, values)
    if kind == "table":
        return _table(item, values)
    if kind == "person":
        counted = Counter(values).most_common(TEXTS_SHOWN)
        somebody = i18n.t("forms.somebody", locale)
        return {"bars": [{"key": id, "label": names.people.get(id, somebody), "count": count} for id, count in counted]}
    if kind == "file":
        files = [{"id": id, "name": names.files[id]} for value in values for id in value if id in names.files]
        return {"files": files[:TEXTS_SHOWN], "total": len(files)}
    if kind in ("date", "time"):
        return _moments(kind, values)
    return {"texts": values[:TEXTS_SHOWN], "total": len(values)}


def _choices(item, values):
    chosen = Counter(OTHER if isinstance(one, dict) else one for value in values for one in _list(value))
    bars = [
        {"key": option["id"], "label": option["label"], "count": chosen[option["id"]]} for option in item["options"]
    ]
    others = [one[OTHER] for value in values for one in _list(value) if isinstance(one, dict)]
    if item["other"] or others:
        bars.append({"key": OTHER, "count": len(others)})
    return {"bars": bars, "texts": others[:TEXTS_SHOWN], "total": len(others)}


def _scale(item, values):
    low, high = item.get("low", 1), item["high"]
    counted = Counter(values)
    told = {
        "bars": [{"key": number, "count": counted[number]} for number in range(low, high + 1)],
        "average": round(statistics.fmean(values), 1) if values else None,
        "most": high,
    }
    if item["type"] == "scale" and (low, high) == (0, 10) and values:
        fans, critics = (sum(low <= value <= high for value in values) for low, high in ((9, 10), (0, 6)))
        told["nps"] = {
            "score": round(100 * (fans - critics) / len(values)),
            "promoters": fans,
            "passives": len(values) - fans - critics,
            "detractors": critics,
        }
    return told


def _numbers(values):
    if not values:
        return {"bars": []}
    return {
        "bars": _bars(values, min(values), max(values)),
        "average": round(statistics.fmean(values), 2),
        "middle": statistics.median(values),
        "least": min(values),
        "most": max(values),
        "sum": round(sum(values), 6),
    }


def _bars(values, low, high):
    """One bar for each number while they are few and whole, otherwise ten of the same width."""
    if all(value == int(value) for value in values) and high - low < 2 * BARS:
        counted = Counter(int(value) for value in values)
        return [{"key": number, "count": counted[number]} for number in range(int(low), int(high) + 1)]
    width = (high - low) / BARS or 1
    counted = Counter(min(int((value - low) / width), BARS - 1) for value in values)
    return [
        {"key": at, "from": round(low + at * width, 2), "to": round(low + (at + 1) * width, 2), "count": counted[at]}
        for at in range(BARS)
    ]


def _ranking(item, values):
    """The best place first."""
    places = defaultdict(list)
    for value in values:
        for place, id in enumerate(value, 1):
            places[id].append(place)
    ranked = [
        {
            "key": option["id"],
            "label": option["label"],
            "place": round(statistics.fmean(places[option["id"]]), 1) if places[option["id"]] else None,
            "first": places[option["id"]].count(1),
        }
        for option in item["options"]
    ]
    return {"ranked": sorted(ranked, key=lambda row: (row["place"] is None, row["place"]))}


def _table(item, values):
    counted = Counter((row, one) for value in values for row, chosen in value.items() for one in _list(chosen))
    return {
        "columns": [{"key": column["id"], "label": column["label"]} for column in item["columns"]],
        "rows": [
            {
                "key": row["id"],
                "label": row["label"],
                "counts": [counted[row["id"], column["id"]] for column in item["columns"]],
            }
            for row in item["rows"]
        ],
    }


def _moments(kind, values):
    """Days while there are not too many of them, then months, then years. Times by the hour."""
    if kind == "time":
        cut = 2
    else:
        cut = next((cut for cut in (10, 7) if len({value[:cut] for value in values}) <= 31), 4)
    counted = Counter(value[:cut] for value in values)
    return {
        "bars": [{"key": key, "count": counted[key]} for key in sorted(counted)],
        "unit": {2: "hour", 10: "day", 7: "month", 4: "year"}[cut],
    }


def rows(form, filters, offset=0, size=A_PAGE):
    """A page of single answers: `{"count", "hidden", "results"}`"""
    if is_hidden(form):
        return {"count": form.answers.count(), "hidden": True, "results": []}
    found = filtered(form, filters)
    return {"count": found.count(), "hidden": False, "results": shown(form, found[offset : offset + size])}


def filtered(form, filters):
    found = answers_of(form).select_related("person", "version")
    if filters.get("from"):
        found = found.filter(day__gte=filters["from"])
    if filters.get("to"):
        found = found.filter(day__lte=filters["to"])
    if question := filters.get("question"):
        # Not as `values__<ID>`, because an ID may be a word that the database layer knows, such as "contains".
        found = found.annotate(given=KeyTransform(question, "values")).filter(_with(filters.get("value")))
    if words := filters.get("q"):
        named = Q() if sharing.of(form)["anonymous"] else Q(person__display_name__icontains=words)
        found = found.annotate(text=Cast("values", TextField())).filter(
            Q(text__icontains=json.dumps(words, ensure_ascii=False)[1:-1]) | named
        )
    return found.order_by("id") if sharing.of(form)["anonymous"] else found.order_by("-sent_at", "id")


def _with(value):
    """Any answer, one's own text, an option by its ID, alone or among several, or the value itself."""
    if value in (None, ""):
        return Q(given__isnull=False)
    if value == OTHER:
        return Q(given__has_key=OTHER) | Q(given__contains=[{}])
    if value in ("true", "false"):
        return Q(given=value == "true")
    if value.removeprefix("-").isdecimal():
        return Q(given=int(value))
    return Q(given=value) | Q(given__contains=[value])


def shown(form, answers):
    locale = language(form)
    names = texts.names_in(answers)
    return [_row(answer, locale, names) for answer in answers]


def _row(answer, locale, names):
    definition = answer.version.definition
    items = {item["id"]: item for item in definition["items"]}
    row = {
        "id": answer.id,
        "version": answer.version.number,
        "day": answer.day,
        "sent_at": answer.sent_at,
        "changed_at": answer.changed_at,
        "seconds": answer.seconds,
        "person": answer.person and {"id": answer.person.id, "display_name": answer.person.display_name},
        "score": answer.score,
        "values": {
            id: {"value": value, "text": texts.shown(items[id], value, locale, names)}
            for id, value in answer.values.items()
            if id in items
        },
        "files": [
            {"id": id, "name": names.files[id]}
            for item in items.values()
            if item["type"] == "file"
            for id in answer.values.get(item["id"], ())
            if id in names.files
        ],
    }
    if answer.score is not None:
        result = quiz.result(definition, answer.values)
        row["out_of"] = result["most"]
        row["right"] = {id: one["right"] for id, one in result["questions"].items()}
    return row


def one(form, answer_id):
    """With what was asked in the version that this person saw."""
    answer = answers_of(form).select_related("person", "version").filter(id=answer_id).first()
    if answer is None or is_hidden(form):
        raise NotFound()
    seen = set(rules.shown(answer.version.definition["items"], answer.values))
    items = [item for item in answer.version.definition["items"] if item["id"] in seen]
    return shown(form, [answer])[0] | {"items": items}
