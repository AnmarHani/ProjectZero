# SPDX-License-Identifier: AGPL-3.0-only

import uuid
from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.core import signing
from django.utils import timezone
from freezegun import freeze_time

from projectzero.ai.assistant import seal

pytestmark = [pytest.mark.unit, pytest.mark.feature("assistant")]

SARA, VERA = SimpleNamespace(id=uuid.uuid4()), SimpleNamespace(id=uuid.uuid4())
PLAN = uuid.uuid4()
ACTION = {"kind": "personal.create", "fields": {"title": "اتصال بالمطبعة", "notes": "x" * 500}}


@pytest.fixture
def signed():
    return seal.sign(SARA, PLAN, 3, ACTION)


def test_its_owner_reads_it(signed):
    assert seal.read(SARA, signed) == (str(PLAN), 3, ACTION)


@pytest.mark.feature("assistant")
def test_nobody_else_reads_it(signed):
    with pytest.raises(seal.NotYours) as refused:
        seal.read(VERA, signed)
    assert (refused.value.code, refused.value.status) == ("not_found", 404)


def test_one_changed_character(signed):
    for position in range(0, len(signed), 7):
        other = "A" if signed[position] != "A" else "B"
        with pytest.raises(seal.NotYours):
            seal.read(SARA, signed[:position] + other + signed[position + 1 :])


@pytest.mark.parametrize("text", ["", "x", ":", "a:b:c"])
def test_what_was_never_signed(text):
    with pytest.raises(seal.NotYours):
        seal.read(SARA, text)


def test_what_we_signed_for_something_else():
    held = {"user": str(SARA.id), "plan": str(PLAN), "n": 1, "action": ACTION}
    with pytest.raises(seal.NotYours):
        seal.read(SARA, signing.dumps(held, salt="another"))


def test_it_lasts_half_an_hour(signed):
    now = timezone.now()
    with freeze_time(now + timedelta(minutes=29)):
        assert seal.read(SARA, signed)[1] == 3
    with freeze_time(now + timedelta(minutes=31)):
        with pytest.raises(seal.Expired) as refused:
            seal.read(SARA, signed)
        assert (refused.value.code, refused.value.status) == ("plan_expired", 409)
        with pytest.raises(seal.NotYours):
            seal.read(VERA, signed)
