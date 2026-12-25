# SPDX-License-Identifier: AGPL-3.0-only

"""The made-up company is played through the same addresses as the web app. This fails when one of them has changed."""

from collections import Counter

import pytest
from django.core.management import CommandError, call_command

from projectzero.core.job_models import Job
from projectzero.forms.form_models import Answer
from projectzero.org import people
from projectzero.org.access import ownership
from projectzero.req.models import Request
from projectzero.sample import projects, requests, surveys
from projectzero.sample.people import DOMAIN, PEOPLE
from plane.db.models import Issue, Project

pytestmark = pytest.mark.django_db(transaction=True)


def test_the_company_works_for_eight_weeks_on_an_empty_server_only(capsys):
    call_command("pz_sample_organization", language="ar", password="Sample-Harbour-38")
    assert "Sample-Harbour-38" in capsys.readouterr().out

    assert people.active().count() == len(PEOPLE)
    assert people.active().get(id=ownership.current_id()).email == f"layla@{DOMAIN}"
    assert Project.objects.filter(identifier__in=[each["code"] for each in projects.ALL]).count() == len(projects.ALL)
    assert Issue.objects.filter(name="تركيب البار", state__group="started").exists()
    sent = Request.objects.system("test")
    assert sent.count() == len(requests.ALL)
    assert sent.filter(status__standard="closed").count() == sum(r[5][0] == "done" for r in requests.ALL)
    # One form for guests, and an anonymous one for the people of the company.
    colleagues = sum(number % 7 != 3 for number in range(len(PEOPLE)))
    assert sorted(Counter(Answer.objects.values_list("form", flat=True)).values()) == [colleagues, surveys.GUESTS]
    assert not Answer.objects.exclude(person=None).exists()
    # Nothing that anybody would have to look after, and nothing that waits for a mail server.
    assert not Job.objects.filter(state="failed").exists()
    assert not Job.objects.filter(kind="core.email").exists()

    with pytest.raises(CommandError, match="accounts on this server already"):
        call_command("pz_sample_organization")
