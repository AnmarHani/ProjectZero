# SPDX-License-Identifier: AGPL-3.0-only

"""Founds the made-up company and plays its eight weeks, in the order in which things happened."""

from unittest import mock
from zoneinfo import ZoneInfo

from django.utils import timezone

from projectzero.core import mail
from projectzero.org import setup
from projectzero.sample import asking, founding, surveys, working, writing
from projectzero.sample.clock import Days
from projectzero.sample.company import WEEK, ZONE, Company
from plane.celery import app as celery


class NotEmpty(Exception):
    """People work on this server already."""


def run(language, password, say=lambda text: None):
    if not setup.needed():
        raise NotEmpty()
    # What people do has its consequences at once and at the same moment, not later and today.
    eager = celery.conf.task_always_eager
    celery.conf.task_always_eager = True
    # Nobody of them has a mailbox.
    no_mail = mock.patch.object(mail, "send", lambda *given, **more: None)
    no_mail.start()
    try:
        zone = ZoneInfo(ZONE)
        now = timezone.now().astimezone(zone)
        company = Company(language, Days(now.date(), zone, WEEK[language][1]), password, say)
        founding.found(company)
        say("The company and its people are there.")
        for step in (working.plan, asking.plan, surveys.plan, writing.plan):
            step(company)
        company.play()
        say("Eight weeks of work are done.")
        writing.finish(company)
    finally:
        no_mail.stop()
        celery.conf.task_always_eager = eager
    return company
