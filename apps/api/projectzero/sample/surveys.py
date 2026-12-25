# SPDX-License-Identifier: AGPL-3.0-only

"""The two forms: what guests think of the winter drinks, and how the work is going."""

import random
from hashlib import sha256
from itertools import count

from django.contrib.auth.models import AnonymousUser

from projectzero.forms import answering, proof
from projectzero.forms.form_models import Form

DRINKS = (
    ("cardamom", ("Cardamom latte", "لاتيه بالهيل"), 9),
    ("dates", ("Date mocha", "موكا بالتمر"), 6),
    ("roses", ("Rose white coffee", "قهوة بيضاء بالورد"), 3),
    ("ginger", ("Ginger flat white", "فلات وايت بالزنجبيل"), 2),
)
REASONS = (
    ("taste", ("The taste", "الطعم"), 8),
    ("smell", ("The smell", "الرائحة"), 5),
    ("sweet", ("Not too sweet", "ليس حلوًا أكثر من اللازم"), 6),
    ("looks", ("How it looks", "شكله"), 2),
)
CAFES = (
    ("harbour", ("Harbour", "الميناء"), 5),
    ("oldtown", ("Old Town", "البلدة القديمة"), 4),
    ("campus", ("University", "الجامعة"), 6),
    ("station", ("Station", "المحطة"), 3),
)
WORDS = (
    ("Less sugar, and leave the rest as it is.", "سكر أقل، والباقي كما هو."),
    ("The one with cardamom reminds me of my grandmother's kitchen.", "لاتيه الهيل يذكّرني بمطبخ جدتي."),
    ("Friendly team, long queue at eight.", "فريق لطيف، والصف طويل عند الثامنة."),
    ("Could you have oat milk at the station too?", "هل يمكن توفير حليب الشوفان في فرع المحطة؟"),
    ("Best coffee near the university.", "أفضل قهوة قرب الجامعة."),
    ("A smaller cup would be enough for me.", "كوب أصغر يكفيني."),
    ("The rose one looks lovely on the table.", "القهوة بالورد شكلها جميل على الطاولة."),
)
GUESTS = 74
# What the people at work say, for the questions of the example "satisfaction".
MOODS = (
    ("agree", "partly", "partly"),
    ("agree", "agree", "partly"),
    ("agree", "agree", "disagree"),
    ("partly", "agree", "agree"),
)
OPEN = (
    ("The new rota is much fairer.", "جدول المناوبات الجديد أكثر عدلًا."),
    ("Two grinders are too old.", "مطحنتان قديمتان جدًا."),
    ("More training on the new machine would help.", "نحتاج إلى تدريب أكثر على الآلة الجديدة."),
)


def plan(company):
    chance, visitor = random.Random(38), count(1)
    # Before anybody can answer, also when the first days fall on a weekend and move to the same morning.
    company.then(company.days.moment(-24, 7), _ask_guests)
    for _ in range(GUESTS):
        day, hour = chance.randint(-23, 0), chance.randint(8, 19)
        moment = company.days.moment(day, hour, minute := chance.randint(0, 59))
        if moment > company.now:
            moment = company.days.moment(-20, hour, minute)
        company.then(moment, _guest, chance, next(visitor))
    company.then(company.days.moment(-12, 8), _ask_everybody)
    for number, who in enumerate(company.people):
        if number % 7 != 3:
            company.then(company.days.moment(-11 + number % 5, 9 + number % 7), _say, who, number)


def _publish(person, form, **change):
    form = person.ours("patch", f"forms/{form['id']}/", {"revision": form["revision"], **change})
    return person.ours("post", f"forms/{form['id']}/publish/", {})


def _ask_guests(company):
    def options(rows):
        return [{"id": key, "label": company.t(label)} for key, label, _ in rows]

    items = [
        {"id": "visit", "type": "stars", "title": ("How was your visit?", "كيف كانت زيارتك؟"), "required": True},
        {"id": "where", "type": "choice", "title": ("Which café were you in?", "أي مقهى زرت؟"), "options": CAFES},
        {
            "id": "drink",
            "type": "choice",
            "title": ("Which drink should stay after winter?", "أي مشروب نُبقي بعد الشتاء؟"),
            "options": DRINKS,
            "required": True,
        },
        {
            "id": "reasons",
            "type": "choices",
            "title": ("What do you like about it?", "ما الذي يعجبك فيه؟"),
            "options": REASONS,
        },
        {"id": "words", "type": "long_text", "title": ("A sentence for the barista", "جملة لمعدّ القهوة")},
    ]
    draft = {
        "title": company.t(("Which winter drink stays?", "أي مشروب شتوي نُبقي؟")),
        "description": company.t(
            (
                "Five questions. Your answers decide what we pour in spring.",
                "خمسة أسئلة، وإجاباتك تحدد ما نقدمه في الربيع.",
            )
        ),
        "language": company.language,
        "color": "#0B6B6B",
        "end": {"text": company.t(("Thank you. See you at the bar.", "شكرًا لك. نراك قريبًا.")), "url": ""},
        "items": [
            item
            | {"title": company.t(item["title"])}
            | ({"options": options(item["options"])} if "options" in item else {})
            for item in items
        ],
    }
    asks = company.people["salma"]
    form = asks.ours("post", "forms/", {})
    _publish(asks, form, draft=draft, settings={"who": "anybody"})
    company.guests = form["id"]


def _ask_everybody(company):
    asks = company.people["sara"]
    form = asks.ours("post", "forms/", {"example": "satisfaction"})
    _publish(asks, form)
    company.everybody = form["id"]


def _guest(company, chance, number):
    def one(rows):
        return chance.choices([key for key, *_ in rows], [weight for *_, weight in rows])[0]

    form = Form.objects.select_related("live").get(id=company.guests)
    values = {
        "visit": chance.choices([5, 4, 3, 2], [10, 8, 3, 1])[0],
        "where": one(CAFES),
        "drink": one(DRINKS),
        "reasons": sorted({one(REASONS), one(REASONS)}),
    }
    if number % 6 == 0:
        values["words"] = company.t(WORDS[number // 6 % len(WORDS)])
    body = {
        "version": form.live.number,
        "values": values,
        "proof": _solved(form.id),
        "seconds": chance.randint(40, 170),
    }
    # Each guest comes from an address of their own, from the range that is kept for examples.
    _send(form, AnonymousUser(), f"198.51.100.{number}", body)


def _send(form, person, address, body):
    """Like the page of the form, which says what is kept of a person."""
    answering.send(form.key, person, address, body | {"keeps": answering.page(form.key, person)["keeps"]})


def _solved(form_id):
    """What the browser of a guest works out."""
    asked = proof.ask(form_id)
    fits = (
        n for n in range(proof.MOST + 1) if sha256(f"{asked['salt']}{n}".encode()).hexdigest() == asked["challenge"]
    )
    return {"salt": asked["salt"], "number": next(fits), "signature": asked["signature"]}


def _say(company, who, number):
    form = Form.objects.select_related("live").get(id=company.everybody)
    order = ["learn", "hours", "talks", "place"]
    mood = MOODS[number % len(MOODS)]
    values = {
        "overall": 3 + number % 3,
        "aspects": dict(zip(("goals", "tools", "team"), mood, strict=True)) | {"load": ("agree", "partly")[number % 2]},
        "better": order[number % 4 :] + order[: number % 4],
        "recommend": (9, 8, 10, 7, 9, 6)[number % 6],
    }
    if number % 4 == 0:
        values["open"] = company.t(OPEN[number // 4 % len(OPEN)])
    body = {"version": form.live.number, "values": values}
    _send(form, company.people[who].user, "198.51.100.200", body)
