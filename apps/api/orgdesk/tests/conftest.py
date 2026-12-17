# SPDX-License-Identifier: AGPL-3.0-only

import uuid

import pytest
from rest_framework.test import APIClient

from plane.db.models import Profile, User, Workspace


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def make_user(db):
    """`make_user("sara@example.com", first_name="Sara", language="ar")`: a person with a profile, as after sign-in."""

    def make(email, *, language="en", **kw):
        user = User.objects.create(email=email, username=uuid.uuid4().hex, **kw)
        Profile.objects.create(user=user, language=language)
        return user

    return make


@pytest.fixture
def workspace(make_user):
    """The single workspace. Its owner gets no membership row: who may do what is set by each test."""
    return Workspace.objects.create(name="Northwind", slug="northwind", owner=make_user("owner@example.com"))
