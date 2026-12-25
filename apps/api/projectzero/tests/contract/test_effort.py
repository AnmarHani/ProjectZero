# SPDX-License-Identifier: AGPL-3.0-only

"""Time estimates: who sets and sees them, and where they show."""

import uuid
from types import SimpleNamespace

import pytest
from django.utils import timezone

from projectzero.core.errors import Invalid
from projectzero.items import exports, query
from projectzero.items.effort_models import Effort
from projectzero.proj.time_models import TimeEntry
from projectzero.tests.desk import caller, refusal
from projectzero.tests.give import give
from plane.db.models import Issue, IssueActivity, Project, State

pytestmark = [pytest.mark.contract, pytest.mark.django_db, pytest.mark.feature("workload")]


@pytest.fixture
def web(workspace, make_user):
    project = Project.objects.create(name="Website", identifier="WEB", workspace=workspace, network=0)
    State.objects.create(name="Todo", project=project, group="unstarted", default=True, color="#333")
    found = SimpleNamespace(project=project, item=Issue.objects.create(project=project, name="Design"))
    for name, role in (("sara", "editor"), ("vera", "reader"), ("mona", "manager")):
        person = make_user(f"{name}@example.com", display_name=name.title())
        give(person, role, {"project": project.id})
        setattr(found, name, person)
    found.path = f"items/{found.item.id}/effort/"
    return found


def log(item, user, minutes):
    return TimeEntry.objects.create(issue=item, user=user, entry_date=timezone.now().date(), minutes=minutes)


def test_an_editor_sets_it_and_a_reader_sees_it_with_the_logged_time(web):
    log(web.item, web.sara, 90)
    answer = caller(web.sara)("PUT", web.path, {"minutes": 480})
    assert answer.status_code == 200, answer.content
    assert answer.json() == {"estimate": 480, "logged": 90}
    assert refusal(caller(web.vera)("PUT", web.path, {"minutes": 60}))[0] == 403
    [entry] = IssueActivity.objects.filter(issue=web.item, field="effort")
    assert (entry.old_value, entry.new_value, entry.actor) == (None, "480", web.sara)


def test_it_is_taken_away_and_checked(web):
    call = caller(web.sara)
    call("PUT", web.path, {"minutes": 480})
    assert call("PUT", web.path, {"minutes": None}).json()["estimate"] is None
    assert not Effort.objects.exists()
    for wrong in (0, -5, 600_001, "soon"):
        assert call("PUT", web.path, {"minutes": wrong}).status_code == 422


def test_what_somebody_cannot_open_is_not_there(web, make_user):
    other = caller(make_user("other@example.com"))
    for path in (web.path, f"items/{uuid.uuid4()}/effort/"):
        assert refusal(other("PUT", path, {"minutes": 60})) == (404, "not_found")
    caller(web.sara)("PUT", web.path, {"minutes": 60})
    ids = {"ids": [str(web.item.id), str(uuid.uuid4())]}
    assert other("POST", "items/effort/read/", ids).json()["items"] == {}
    seen = caller(web.vera)("POST", "items/effort/read/", ids).json()
    assert seen == {"minutes_a_day": 480, "items": {str(web.item.id): {"estimate": 60, "logged": 0}}}


def test_a_list_is_filtered_by_it_in_hours(web):
    short, none = (Issue.objects.create(project=web.project, name=name) for name in ("Short", "None"))
    Effort.objects.create(issue=web.item, minutes=600)
    Effort.objects.create(issue=short, minutes=30)

    def found(tree):
        rows, dropped = query.apply(Issue.objects.all(), tree, web.sara.id)
        assert not dropped
        return set(rows.values_list("name", flat=True))

    assert found({"effort__gte": 4}) == {"Design"}
    assert found({"effort__range": "0,1.5"}) == {"Short"}
    assert found({"effort__isnull": "true"}) == {none.name}
    with pytest.raises(Invalid):
        found({"effort__icontains": "4"})


def test_an_export_gives_both_times_in_hours(web):
    Effort.objects.create(issue=web.item, minutes=390)
    log(web.item, web.sara, 90)
    given = {"project": web.project.id, "columns": ["effort", "logged"], "params": {}}
    made = exports.build(web.sara, given)
    assert made.headers[-2:] == ["Time estimate (hours)", "Time logged (hours)"]
    assert made.rows[0][-2:] == [6.5, 1.5]
