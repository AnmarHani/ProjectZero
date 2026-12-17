# SPDX-License-Identifier: AGPL-3.0-only

"""Reads a day from words such as "next friday" or «بعد 3 أيام». What can mean several days, such as 5/1 or "next week",
is not read: nobody notices a wrong date."""

import re
from calendar import monthrange
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

from orgdesk.ai.assistant.help import same_spelling
from orgdesk.core.models import OrgSettings


def _numbered(*lists, start):
    """{word: number}, counted from `start`. Each list holds the words for one number."""
    return {same_spelling(word): n for n, words in enumerate(lists, start) for word in words.split(",")}


def _any(words):
    return "|".join(words)


AHEAD = {
    same_spelling(words): days
    for words, days in {
        **{"today": 0, "tomorrow": 1, "day after tomorrow": 2},
        **{"اليوم": 0, "غدًا": 1, "غد": 1, "بكرة": 1, "بعد غد": 2},
        # Arabic has a form for two, and needs no number for it or for one.
        **{"بعد يوم": 1, "بعد يومين": 2, "بعد أسبوع": 7, "بعد أسبوعين": 14},
    }.items()
}
NUMBERS = _numbered(
    *("a,an,one", "two", "three,ثلاثة,ثلاث", "four,أربعة,أربع", "five,خمسة,خمس", "six,ستة,ست", "seven,سبعة,سبع"),
    *("eight,ثمانية,ثماني", "nine,تسعة,تسع", "ten,عشرة,عشر"),
    start=1,
)
UNITS = dict.fromkeys(map(same_spelling, ("day", "days", "أيام", "يومًا", "يوم")), 1)
UNITS |= dict.fromkeys(map(same_spelling, ("week", "weeks", "أسابيع", "أسبوعًا", "أسبوع")), 7)
WEEKDAYS = _numbered(
    *("sunday,sun,الأحد", "monday,mon,الاثنين", "tuesday,tues,tue,الثلاثاء", "wednesday,wed,الأربعاء"),
    *("thursday,thurs,thur,thu,الخميس", "friday,fri,الجمعة", "saturday,sat,السبت"),
    start=0,
)
MONTHS = _numbered(
    *("january,jan,يناير,كانون الثاني", "february,feb,فبراير,شباط", "march,mar,مارس,آذار", "april,apr,أبريل,نيسان"),
    *("may,مايو,أيار", "june,jun,يونيو,يونيه,حزيران", "july,jul,يوليو,يوليه,تموز", "august,aug,أغسطس,آب"),
    *("september,sept,sep,سبتمبر,أيلول", "october,oct,أكتوبر,تشرين الأول", "november,nov,نوفمبر,تشرين الثاني"),
    "december,dec,ديسمبر,كانون الأول",
    start=1,
)

# "on friday", "by the end of the month", «في يوم الخميس»
BEFORE = re.compile(r"^(?:(?:on|by|this|the|في|يوم|هذا) )+")
COUNTED = re.compile(rf"(?:in|بعد) (\d{{1,3}}|{_any(NUMBERS)}) ({_any(UNITS)})")
WEEKDAY = re.compile(rf"(next )?({_any(WEEKDAYS)})(?: (?:القادم|المقبل)ه?)?")
END_OF_MONTH = re.compile(r"end of (?:(?:the|this) )?month|(?:نهايه|اخر) (?:هذا )?الشهر(?: الحالي)?")
ISO = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})")
_DAY, _MONTH, _YEAR = r"(?P<day>\d{1,2})(?:st|nd|rd|th)?", rf"(?P<month>{_any(MONTHS)})", r"(?: (?P<year>\d{4}))?"
DAY_FIRST = re.compile(rf"{_DAY}(?: of)? {_MONTH}{_YEAR}")
MONTH_FIRST = re.compile(rf"{_MONTH} {_DAY}{_YEAR}")


def zone():
    """The organization's time zone."""
    return ZoneInfo(OrgSettings.get().timezone)


def today():
    """The day there."""
    return timezone.localdate(timezone=zone())


def read(words, today):
    """The day, or None when these words name none.

    A weekday is the first one after today, and "next friday" is the one of next week, which begins on Sunday. «القادم»
    means the first one after today. A date without a year is the first one that has not passed.
    """
    text = BEFORE.sub("", same_spelling(re.sub(r"[,،.]", " ", words)))
    if text in AHEAD:
        return today + timedelta(days=AHEAD[text])
    if found := COUNTED.fullmatch(text):
        count, unit = found.groups()
        return today + timedelta(days=int(NUMBERS.get(count, count)) * UNITS[unit])
    if found := WEEKDAY.fullmatch(text):
        of_next_week = WEEKDAYS[found[2]] - today.isoweekday() % 7 + 7
        return today + timedelta(days=of_next_week if found[1] or of_next_week <= 7 else of_next_week - 7)
    if END_OF_MONTH.fullmatch(text):
        return today.replace(day=monthrange(today.year, today.month)[1])
    if found := ISO.fullmatch(text):
        return _date(*map(int, found.groups()))
    if found := DAY_FIRST.fullmatch(text) or MONTH_FIRST.fullmatch(text):
        month, day = MONTHS[found["month"]], int(found["day"])
        if found["year"]:
            return _date(int(found["year"]), month, day)
        this_year = _date(today.year, month, day)
        return this_year if this_year and this_year >= today else _date(today.year + 1, month, day)
    return None


def _date(year, month, day):
    try:
        return date(year, month, day)
    except ValueError:
        return None
