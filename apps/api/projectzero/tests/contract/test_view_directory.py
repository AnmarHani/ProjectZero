# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

import pytest

from projectzero.tests.contract.test_view_sharing import W, entry, env, make_view, no_tasks, send, shared  # noqa: F401

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("views")]
DIRECTORY = "/api/pz/views/"


def test_both_scopes_search_and_revocation(env):  # noqa: F811
    owner, inside, outsider = (env.client[name] for name in ("owner", "inside", "outside"))
    project = env.project_url + "views/"
    mine = make_view(owner, project, name="My plan")
    chosen = make_view(owner, project, name="Launch", name_ar="إطلاق", pz=shared(entry("team", env.team)))
    global_view = make_view(
        owner,
        W + "views/",
        name="Launch everywhere",
        pz={"sharing": "everyone"},
        rich_filters={"project_id__in": str(env.project.id)},
        display_filters={"layout": "gantt_chart"},
    )

    def rows(who, **options):
        result = who.get(DIRECTORY, options)
        assert result.status_code == 200, result.content
        return result.json()["results"]

    def ids(who, **options):
        return {row["id"] for row in rows(who, **options)}

    assert ids(owner, tab="mine") == {mine["id"], chosen["id"], global_view["id"]}
    assert ids(inside, tab="shared", q="Launch", project=env.project.id) == {chosen["id"], global_view["id"]}
    assert ids(inside, q="إطل") == {chosen["id"]}
    assert not rows(inside, tab="favorites")
    [only] = rows(outsider)
    assert only["projects"] == [] and only["layout"] == "gantt_chart" and only["project_id"] is None
    assert "rich_filters" not in only and "pz" not in only
    assert not rows(outsider, project=env.project.id)
    send(owner, "PATCH", project + chosen["id"] + "/", {"pz": {"sharing": "private"}})
    assert not rows(inside, q="Launch", tab="mine") and ids(inside) == {global_view["id"]}
    assert not rows(inside, workspace="another-workspace")
    assert inside.get(DIRECTORY, {"page": "0"}).status_code == 422
