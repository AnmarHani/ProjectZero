# SPDX-License-Identifier: AGPL-3.0-only

import uuid

import pytest
from django.conf import settings
from django.test import Client
from django.utils import timezone
from rest_framework.test import APIClient

from orgdesk.tests.fake_ai import _fake_ai_server, fake_ai  # noqa: F401
from plane.db.models import Profile, User, Workspace
from plane.license.models import Instance, InstanceAdmin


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


@pytest.fixture
def console(make_user):
    """Signed in to the admin console, which has its own session cookie."""

    def sign_in(user):
        client = Client()
        client.force_login(user)
        client.cookies[settings.ADMIN_SESSION_COOKIE_NAME] = client.cookies[settings.SESSION_COOKIE_NAME].value
        return client

    instance = Instance.objects.create(
        instance_name="x", instance_id="x", current_version="x", last_checked_at=timezone.now(), is_setup_done=True
    )
    admin = make_user("admin@example.com")
    InstanceAdmin.objects.create(instance=instance, user=admin, role=20)
    return {"admin": sign_in(admin), "person": sign_in(make_user("sara@example.com"))}
