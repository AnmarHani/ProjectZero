# SPDX-License-Identifier: AGPL-3.0-only

from datetime import UTC, date, datetime

import pytest
from django.utils import timezone

from projectzero.ai import dates
from projectzero.core.models import OrgSettings

pytestmark = [pytest.mark.unit, pytest.mark.feature("ai_tasks")]

THURSDAY = date(2026, 12, 17)
LAST_OF_JANUARY = date(2027, 1, 31)  # A Sunday.

ON_THURSDAY = {
    "2026-12-17": ["today", " Today. ", "اليوم", "اليَوْم"],
    "2026-12-18": ["tomorrow", "by tomorrow", "in a day", "friday", "Fri", "on Friday", "this friday"],
    "2026-12-19": ["the day after tomorrow", "in 2 days", "saturday", "بعد غد", "بعد يومين", "السبت"],
    "2026-12-20": ["in 3 days", "in three days", "sunday", "next Sunday", "بعد 3 أيام", "بعد ثلاثة أيام", "بعد ٣ أيام"],
    # Who means today writes "today".
    "2026-12-24": ["thursday", "next thursday", "in a week", "in 7 days", "الخميس", "بعد أسبوع"],
    "2026-12-25": [
        "next friday",
        "Next Fri",
        "25 Dec",
        "Dec 25th",
        "the 25th of December",
        "25 ديسمبر",
        "25 كانون الأول",
    ],
    "2026-12-28": ["in 11 days", "بعد 11 يومًا", "2026-12-28"],
    "2026-12-31": ["end of the month", "by the end of this month", "end of month", "نهاية الشهر", "آخر الشهر"],
    # The next one, and it is in the next year.
    "2027-01-05": ["5 Jan", "Jan. 5", "January 5, 2027", "5 January 2027", "5 يناير", "يوم 5 يناير 2027", "2027-01-05"],
    "2027-01-07": ["in three weeks", "in 3 weeks", "بعد 3 أسابيع", "بعد ثلاثة أسابيع"],
    "2026-01-05": ["5 Jan 2026", "2026-01-05"],
}
MORE_ARABIC = {
    "2026-12-18": ["غدًا", "غدا", "غداً", "يوم غد", "الجمعة", "الجمعه", "يوم الجمعة القادم", "الجمعة القادمة", "بعد يوم"],
    "2026-12-21": ["الاثنين", "الإثنين", "في يوم الاثنين المقبل"],
    "2026-12-31": ["نهاية هذا الشهر", "في نهاية الشهر الحالي", "بعد أسبوعين"],
}


@pytest.mark.parametrize("day, words", [(day, each) for day, some in ON_THURSDAY.items() for each in some])
def test_on_a_thursday(day, words):
    assert dates.read(words, THURSDAY) == date.fromisoformat(day)


@pytest.mark.feature("arabic")
@pytest.mark.parametrize("day, words", [(day, each) for day, some in MORE_ARABIC.items() for each in some])
def test_more_arabic_on_a_thursday(day, words):
    assert dates.read(words, THURSDAY) == date.fromisoformat(day)


@pytest.mark.parametrize(
    "words, day",
    [
        ("tomorrow", "2027-02-01"),
        ("in two weeks", "2027-02-14"),
        ("sunday", "2027-02-07"),
        ("next saturday", "2027-02-13"),
        ("saturday", "2027-02-06"),
        ("end of the month", "2027-01-31"),
        ("31 Jan", "2027-01-31"),
        ("5 Jan", "2028-01-05"),
        ("28 Feb", "2027-02-28"),
        ("29 Feb", "2028-02-29"),
        ("نهاية الشهر", "2027-01-31"),
        ("الأحد", "2027-02-07"),
        ("غدًا", "2027-02-01"),
    ],
)
def test_on_the_last_day_of_january(words, day):
    assert dates.read(words, LAST_OF_JANUARY) == date.fromisoformat(day)


@pytest.mark.parametrize(
    "words",
    [
        *(
            "",
            " ",
            "?",
            "soon",
            "asap",
            "next week",
            "in a few days",
            "in days",
            "before friday",
            "friday?",
            "jan",
            "5",
        ),
        # The day or the month first? Nobody knows.
        *("5/1/2027", "05.01.2027", "1-5-2027", "03/04"),
        *("2026-02-30", "2026-13-01", "0000-01-01", "31 Feb", "29 Feb", "40 Jan", "0 Jan", "friday 2026-12-19"),
        *("قريبًا", "الأسبوع القادم", "بعد أيام", "قبل الخميس", "31 فبراير", "أحد"),
    ],
)
def test_what_names_no_day(words):
    assert dates.read(words, THURSDAY) is None


@pytest.mark.django_db
def test_today_is_the_day_where_the_organization_is(monkeypatch):
    monkeypatch.setattr(timezone, "now", lambda: datetime(2026, 12, 17, 22, 30, tzinfo=UTC))
    assert dates.today() == date(2026, 12, 17)
    OrgSettings.objects.update(timezone="Asia/Amman")
    assert dates.today() == date(2026, 12, 18)
