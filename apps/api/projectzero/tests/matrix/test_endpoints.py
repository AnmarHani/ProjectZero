# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import json

import pytest
from django.test import Client, RequestFactory
from django.utils import timezone

from projectzero.core.errors import not_found_response
from projectzero.core.permissions import CATALOGUE, DEPARTMENT, ORGANIZATION, PROJECT, TYPE
from projectzero.ins.dashboard_models import Dashboard
from projectzero.org import changes
from projectzero.tests.desk import as_if, desk, person, send, set_people  # noqa: F401
from projectzero.tests.give import ORG, give
from projectzero.tests.matrix.endpoints import ENDPOINTS
from projectzero.tests.matrix.test_access_matrix import PENDING
from plane.db.models import Issue, Project

pytestmark = [pytest.mark.contract, pytest.mark.feature("coverage")]


def test_each_permission_in_use_has_an_endpoint():
    assert ENDPOINTS.keys() == CATALOGUE.keys() - PENDING.keys()
    for key, endpoint in ENDPOINTS.items():
        assert endpoint.place in CATALOGUE[key].acts_on
        assert key not in endpoint.prerequisites


@pytest.fixture
def endpoint_context(desk, workspace, permission):  # noqa: F811
    project = Project.objects.create(
        name="Matrix project", identifier="MATRIX", workspace=workspace, network=0, is_time_tracking_enabled=True
    )
    item = Issue.objects.create(name="Matrix item", project=project)
    type_id = str(desk.laptop.id)
    places = {
        ORGANIZATION: ORG,
        DEPARTMENT: {"department": desk.it.id},
        PROJECT: {"project": project.id},
        TYPE: {"type": desk.laptop.id},
    }
    values = {
        "person_id": str(desk.sara.id),
        "department_id": str(desk.it.id),
        "project_id": str(project.id),
        "issue_id": str(item.id),
        "item_number": f"{project.identifier}-{item.sequence_id}",
        "request_type_id": type_id,
        "department_place": json.dumps({"department": str(desk.it.id)}),
        "project_place": json.dumps({"project": str(project.id)}),
        "today": timezone.localdate().isoformat(),
    }
    if permission == "type.request":
        with changes.change(desk.mona) as change:
            set_people(change, desk.laptop, requesters=[person(desk.sara)])
    if "{request_id}" in ENDPOINTS[permission].address:
        sent = send(desk.sara, desk.laptop)
        if permission == "org.requests.read_shared":
            sent = as_if(sent, shared_with_admins_at=timezone.now())
        values["request_id"] = str(sent.pk)
    return places, values


def request_body(body, values):
    if isinstance(body, list):
        return [request_body(value, values) for value in body]
    if isinstance(body, dict):
        return {key: request_body(value, values) for key, value in body.items()}
    if isinstance(body, str):
        return values.get(body, body)
    return body


@pytest.mark.django_db
@pytest.mark.parametrize("permission", ENDPOINTS)
def test_endpoint_requires_its_permission(make_user, endpoint_context, permission):
    endpoint = ENDPOINTS[permission]
    places, values = endpoint_context
    place = places[endpoint.place]
    yes, no = make_user("allowed@example.com"), make_user("refused@example.com")
    give(yes, "owner" if permission == "org.admins.manage" else [permission, *endpoint.prerequisites], place)
    if endpoint.place == ORGANIZATION:
        # All other delegable permissions. The Owner alone holds org.admins.manage.
        others = [
            key
            for key, spec in CATALOGUE.items()
            if ORGANIZATION in spec.acts_on and key not in (permission, "org.admins.manage")
        ]
        give(no, others, place)
    elif endpoint.prerequisites:
        give(no, list(endpoint.prerequisites), place)

    body = json.dumps(request_body(endpoint.body, values))

    def call(user):
        if "{dashboard_id}" in endpoint.address:
            page = Dashboard.objects.create(owner=user, name_en="Report", filters={"project_id": values["project_id"]})
            values["dashboard_id"] = str(page.id)
        address = endpoint.address.format(**values)
        client = Client()
        client.force_login(user)
        return client.generic(endpoint.method, address, body, "application/json")

    refused = call(no)
    assert refused.status_code == endpoint.denied, refused.content
    if endpoint.denied == 404:
        assert refused.content == not_found_response(RequestFactory().get("/")).content

    allowed = call(yes)
    assert allowed.status_code == endpoint.allowed, allowed.content
