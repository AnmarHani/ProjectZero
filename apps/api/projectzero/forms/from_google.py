# SPDX-License-Identifier: AGPL-3.0-only

"""A form of Google Forms as one of ours. Nothing here calls Google: `google` does.

The IDs come from those at Google, so the same question has the same ID each time the form is read.
"""

import re
from hashlib import sha256

from projectzero.forms import definition

_ADDRESS = re.compile(
    r"(?:https?://)?docs\.google\.com/(?:a/[\w.-]+/)?forms/(?:u/\d+/)?d/(?!e/)([\w-]{20,100})(?:[/?#].*)?"
)
_ID = re.compile(r"[\w-]{20,100}")
# The address for people who answer. It has another ID, which opens nothing.
_FOR_ANSWERS = re.compile(r"docs\.google\.com/(?:a/[\w.-]+/)?forms/(?:u/\d+/)?d/e/|forms\.gle/")
_CHOICES = {"RADIO": "choice", "CHECKBOX": "choices", "DROP_DOWN": "dropdown"}
EMAIL = "email"
# What Google has and we do not, as `forms.google_lost_…`.
PICTURES, JUMPS, UPLOADS, OPTIONS = "pictures", "jumps", "uploads", "options"


def id_in(address):
    """The ID in an address, or a code that says what is wrong with it."""
    address = address.strip()
    if _FOR_ANSWERS.search(address):
        return None, "public_address"
    found = _ADDRESS.fullmatch(address)
    id = found[1] if found else address if _ID.fullmatch(address) else None
    return id, None if id else "no_address"


def _id(*parts):
    return f"g{sha256('|'.join(parts).encode()).hexdigest()[:14]}"


def read(body, *, title, email_title):
    """`(our definition, what is lost)`. `title` is for a form without one."""
    info, settings, lost, items = body.get("info") or {}, body.get("settings") or {}, set(), []
    if settings.get("emailCollectionType") in ("VERIFIED", "RESPONDER_INPUT"):
        items.append({"id": _id(EMAIL), "type": "email", "title": email_title})
    is_quiz = bool((settings.get("quizSettings") or {}).get("isQuiz"))
    for each in body.get("items") or []:
        if item := _item(each, is_quiz, lost):
            items.append(item)
    text = " ".join([info.get("title") or "", *(item["title"] for item in items)])
    found = {
        "title": (info.get("title") or info.get("documentTitle") or title)[:300],
        "description": (info.get("description") or "")[:5000],
        "language": "ar" if re.search(r"[\u0600-\u06ff]", text) else "en",
        "quiz": "later" if is_quiz else None,
        "items": items[: definition.MOST_ITEMS],
    }
    return definition.clean(found), sorted(lost)


def _item(each, is_quiz, lost):
    title, help = each.get("title") or "", each.get("description") or ""
    if "questionItem" in each:
        if each["questionItem"].get("image"):
            lost.add(PICTURES)
        question = each["questionItem"].get("question") or {}
        found = _question(question, is_quiz, lost)
        required = {"required": bool(question.get("required"))}
        return found and {**found, **required, "id": _id(question["questionId"]), **_said(title or "?", help)}
    if "questionGroupItem" in each:
        return _table(each["questionGroupItem"], title or "?", help, each["itemId"], lost)
    if "imageItem" in each or "videoItem" in each:
        lost.add(PICTURES)
        video = (each.get("videoItem") or {}).get("video") or {}
        help = "\n".join(filter(None, (help, video.get("youtubeUri"))))
        if not title and not help:
            return None
    return {"id": _id(each["itemId"]), "type": definition.SECTION, "title": title[:1000], "help": help[:10_000]}


def _said(title, help):
    return {"title": title[:1000], "help": help[:2000]}


def _question(question, is_quiz, lost):
    if "choiceQuestion" in question:
        found = _choice(question, lost)
    elif "scaleQuestion" in question:
        scale = question["scaleQuestion"]
        found = {
            "type": "scale",
            "low": min(scale.get("low", 0), 1),
            "high": max(scale.get("high", 5), 2),
            "low_label": (scale.get("lowLabel") or "")[:100],
            "high_label": (scale.get("highLabel") or "")[:100],
        }
    elif "ratingQuestion" in question:
        most = question["ratingQuestion"].get("ratingScaleLevel", 5)
        found = {"type": "stars", "high": min(max(most, 3), 10)}
    elif "dateQuestion" in question:
        date = question["dateQuestion"]
        # We have no date without its year, and none with a time.
        found = {"type": "date" if date.get("includeYear") and not date.get("includeTime") else "short_text"}
    elif "timeQuestion" in question:
        found = {"type": "short_text" if question["timeQuestion"].get("duration") else "time"}
    elif "fileUploadQuestion" in question:
        # The files stay in Google Drive, and the answer leads there.
        lost.add(UPLOADS)
        found = {"type": "long_text"}
    elif "textQuestion" in question:
        found = {"type": "long_text" if question["textQuestion"].get("paragraph") else "short_text"}
    else:
        return None
    return found | (_marks(question, found) if is_quiz else {})


def _choice(question, lost):
    choice = question["choiceQuestion"]
    options = choice.get("options") or []
    if any(option.get("goToAction") or option.get("goToSectionId") for option in options):
        lost.add(JUMPS)
    if any(option.get("image") for option in options):
        lost.add(PICTURES)
    labels = _labels(option.get("value") for option in options if not option.get("isOther"))
    is_cut = _is_cut(lost, labels, definition.MOST_OPTIONS)
    kind = _CHOICES.get(choice.get("type"), "choice")
    if len(labels) < 2:
        return {"type": "short_text"}
    return {
        "type": kind,
        "options": [
            {"id": _id(question["questionId"], label), "label": label} for label in labels[: definition.MOST_OPTIONS]
        ],
        # An answer with an option that is left out is kept as its text.
        "other": is_cut or any(option.get("isOther") for option in options),
    }


def _is_cut(lost, found, most):
    if len(found) > most:
        lost.add(OPTIONS)
    return len(found) > most


def _labels(found):
    return list({label.casefold(): label for one in found if (label := " ".join((one or "").split())[:500])}.values())


def _marks(question, found):
    """The points of a quiz, where we know what is right."""
    grading = question.get("grading") or {}
    right = [
        " ".join(answer["value"].split())
        for answer in (grading.get("correctAnswers") or {}).get("answers") or []
        if answer.get("value")
    ]
    if not right or "right" not in definition.TYPES[found["type"]]:
        return {}
    if "options" in found:
        ids = {option["label"].casefold(): option["id"] for option in found["options"]}
        right = [ids[label.casefold()] for label in right if label.casefold() in ids]
    return {"right": right[:20], "points": min(grading.get("pointValue") or 0, definition.MOST_POINTS)} if right else {}


def _table(group, title, help, id, lost):
    questions = [each for each in group.get("questions") or [] if each.get("rowQuestion")]
    columns = (group.get("grid") or {}).get("columns") or {}
    labels = _labels(option.get("value") for option in columns.get("options") or [])
    if group.get("image"):
        lost.add(PICTURES)
    if not questions or len(labels) < 2:
        return None
    _is_cut(lost, questions, definition.MOST_ROWS)
    _is_cut(lost, labels, definition.MOST_COLUMNS)
    return {
        "id": _id(id),
        "type": "table",
        **_said(title, help),
        # With us it means every row.
        "required": all(each.get("required") for each in questions),
        "several": columns.get("type") == "CHECKBOX",
        "rows": [
            {"id": _id(each["questionId"]), "label": _row_label(each, at)}
            for at, each in enumerate(questions[: definition.MOST_ROWS])
        ],
        "columns": [{"id": _id(id, label), "label": label} for label in labels[: definition.MOST_COLUMNS]],
    }


def _row_label(question, at):
    return " ".join((question["rowQuestion"].get("title") or str(at + 1)).split())[:500]


def answers(response, ours):
    """`{ID of our question: what `values` takes}` out of one response at Google."""
    given = {_id(id): _values(answer) for id, answer in (response.get("answers") or {}).items()}
    if response.get("respondentEmail"):
        given[_id(EMAIL)] = [response["respondentEmail"]]
    found = {}
    for item in definition.questions(ours):
        if item["type"] == "table":
            rows = {row["id"]: _cells(item, given.get(row["id"], [])) for row in item["rows"]}
            found[item["id"]] = {row: chosen for row, chosen in rows.items() if chosen}
        elif texts := given.get(item["id"]):
            try:
                found[item["id"]] = _answer(item, texts)
            except ValueError:
                continue
    return found


def _values(answer):
    files = (answer.get("fileUploadAnswers") or {}).get("answers") or []
    if files:
        return [f"https://drive.google.com/open?id={file.get('fileId', '')}" for file in files]
    return [each.get("value") or "" for each in (answer.get("textAnswers") or {}).get("answers") or []]


def _cells(item, texts):
    ids = {column["label"].casefold(): column["id"] for column in item["columns"]}
    chosen = [ids[text.casefold()] for text in texts if text.casefold() in ids]
    return chosen if item["several"] else chosen[0] if chosen else None


def _answer(item, texts):
    kind, first = item["type"], texts[0].strip()
    if kind in definition.CHOICES:
        found = [_option(item, " ".join(text.split())) for text in texts]
        found = [one for one in found if one]
        return found if kind == "choices" else found[0] if found else None
    if kind in definition.NUMBERS:
        return int(float(first))
    if kind == "time":
        return first[:5]
    return "\n".join(texts) if kind == "long_text" else first


def _option(item, text):
    ids = {option["label"].casefold(): option["id"] for option in item["options"]}
    if id := ids.get(text.casefold()):
        return id
    return {definition.OTHER: text[:500]} if item["other"] and text else None
