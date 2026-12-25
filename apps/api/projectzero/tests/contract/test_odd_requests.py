# SPDX-License-Identifier: AGPL-3.0-only

"""Requests that no browser of ours sends, as attacks send them."""

import json
import threading

import pytest
from django.test import Client

from projectzero.core import apps
from projectzero.core.middleware import DEEPEST, too_deep
from projectzero.tests.contract.test_password_tries import PASSWORD, SARA, installed, people  # noqa: F401

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("security")]


def test_json_nested_too_deep_is_refused_before_a_view_reads_it(client):
    deep = "[" * 1000 + "]" * 1000
    answer = client.post("/api/pz/me/tokens/", deep, content_type="application/json")
    assert answer.status_code == 422
    assert answer.json()["details"] == {"fields": {"body": ["too_deep"]}}


def test_what_counts_as_too_deep():
    assert not too_deep(json.dumps({"text": "[" * 500, "rows": [[1]] * 500}).encode())
    assert not too_deep(json.dumps({"text": '\\"' + "{" * 500}).encode())
    assert not too_deep(b"[" * DEEPEST + b"]" * DEEPEST)
    assert too_deep(b"[" * (DEEPEST + 1) + b"]" * (DEEPEST + 1))
    assert too_deep(b'{"a": "]]]]", "b":' + b"[" * (DEEPEST + 1))


def test_threads_get_a_stack_that_c_code_can_go_deep_in():
    assert threading.stack_size() == apps.STACK


def test_a_sign_in_without_the_name_of_a_browser():
    answer = Client().post("/auth/sign-in/", {"email": SARA, "password": PASSWORD})
    assert answer.status_code == 302 and "error" not in answer["Location"]


def test_a_sign_in_from_another_page_is_refused_as_such():
    answer = Client(enforce_csrf_checks=True).post("/auth/sign-in/", {"email": SARA, "password": PASSWORD})
    assert answer.status_code == 403
