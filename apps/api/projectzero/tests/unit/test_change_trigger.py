# SPDX-License-Identifier: AGPL-3.0-only

"""Every change of a work item is reported once, by a database trigger."""

import uuid

import pytest
from django.db import OperationalError, connection, transaction
from django.utils import timezone

from projectzero.core import jobs
from projectzero.core.job_models import Job
from projectzero.items import changes
from projectzero.items.field_models import Field, Value
from projectzero.tests.office import make_project
from plane.db.models import Issue, IssueAssignee, IssueLabel, Label

pytestmark = [
    pytest.mark.unit,
    pytest.mark.django_db,
    pytest.mark.feature("automations"),
    pytest.mark.feature("formulas"),
]

SECRET = "Huda's salary is 4200"


@pytest.fixture
def project(workspace):
    return make_project(workspace, "Fair", "FAIR")


@pytest.fixture
def item(project):
    return make_item(project, "Banner sizes")


@pytest.fixture
def heard():
    """The changes that a listener was given."""
    seen = []
    changes.listen(seen.append)
    yield seen
    changes.stop_listening(seen.append)


def make_item(project, name, **columns):
    return Issue.objects.create(
        project=project, workspace=project.workspace, name=name, state=project.states["unstarted"], **columns
    )


def waiting(issue=None):
    rows = Job.objects.filter(kind=changes.KIND, state=Job.State.QUEUED).order_by("created_at")
    if issue is not None:
        rows = rows.filter(payload__issue=str(issue.id))
    return list(rows)


def forget():
    """As if every report so far had been handled."""
    Job.objects.filter(kind=changes.KIND).delete()


def test_a_new_item_is_reported_as_created(item):
    [job] = waiting(item)
    assert job.payload["created"] is True and job.payload["deleted"] is False
    assert job.dedupe_key == f"{changes.KIND}:{item.id}:person"
    assert job.chain_id is None and job.depth == 0


def test_changes_while_the_report_waits_are_merged_into_it(item):
    forget()
    item.name = "Banner sizes for the fair"
    item.save()
    item.priority = "high"
    item.save(update_fields=["priority"])
    [job] = waiting(item)
    assert {"name", "priority"} <= set(job.payload["columns"])
    assert job.payload["columns"] == sorted(job.payload["columns"])
    assert job.payload["created"] is False


def test_a_save_that_changes_nothing_reports_nothing(item):
    forget()
    item.save()
    assert waiting(item) == []


def test_bulk_updates_are_reported_for_every_item(project):
    items = [make_item(project, f"Item {number}") for number in range(3)]
    forget()
    for each in items:
        each.priority = "urgent"
    Issue.objects.bulk_update(items, ["priority"])
    assert {job.payload["issue"] for job in waiting()} == {str(each.id) for each in items}
    assert all("priority" in job.payload["columns"] for job in waiting())


def test_queryset_updates_and_soft_deletes_are_reported(project, item):
    forget()
    Issue.objects.filter(id=item.id).update(sort_order=1234)
    Issue.objects.filter(id=item.id).update(deleted_at=timezone.now())  # how Plane marks an item as deleted
    [job] = waiting(item)
    assert {"sort_order", "deleted_at"} <= set(job.payload["columns"])


def test_an_item_removed_for_good_is_reported_as_deleted(item):
    forget()
    with connection.cursor() as cursor:
        cursor.execute("DELETE FROM issue_activities WHERE issue_id = %s", [item.id])
        cursor.execute("DELETE FROM issue_sequences WHERE issue_id = %s", [item.id])
        cursor.execute("DELETE FROM issues WHERE id = %s", [item.id])
    [job] = waiting(item)
    assert job.payload["deleted"] is True


def test_assignees_and_labels_are_reported(project, item, make_user):
    forget()
    sara = make_user("sara@example.com")
    IssueAssignee.objects.create(issue=item, assignee=sara, project=project, workspace=project.workspace)
    label = Label.objects.create(name="Print", project=project, workspace=project.workspace)
    IssueLabel.objects.create(issue=item, label=label, project=project, workspace=project.workspace)
    [job] = waiting(item)
    assert set(job.payload["columns"]) == {"assignees", "labels"}


def test_a_custom_value_is_reported_by_its_field(project, item):
    field = Field.objects.create(scope_type="project", project=project, type="number", name_en="Cost")
    forget()
    value = Value.objects.create(field=field, issue=item, value_number=10)
    value.value_number = 12
    value.save()
    [job] = waiting(item)
    assert job.payload["columns"] == [f"field:{field.id}"]
    assert changes.Change.from_payload(job.payload).fields == {field.id}


def test_a_report_holds_no_content(project):
    made = make_item(project, SECRET, description_html=f"<p>{SECRET}</p>")
    made.name = f"{SECRET}, again"
    made.save()
    [job] = waiting(made)
    assert "Huda" not in str(job.payload) and "4200" not in str(job.payload)


def test_a_change_that_is_rolled_back_is_not_reported(item):
    forget()
    with pytest.raises(RuntimeError), transaction.atomic():
        item.name = "Never saved"
        item.save()
        raise RuntimeError
    assert waiting(item) == []


def test_a_change_while_the_report_runs_is_reported_again(item, heard):
    forget()
    item.priority = "low"
    item.save()
    [job] = waiting(item)

    def change_meanwhile(change):
        if len(heard) == 1:
            Issue.objects.filter(id=item.id).update(priority="high")

    changes.listen(change_meanwhile)
    try:
        assert jobs.run_job(job.id)
    finally:
        changes.stop_listening(change_meanwhile)
    [again] = waiting(item)
    assert again.id != job.id and "priority" in again.payload["columns"]


def test_a_chain_is_carried_and_never_merged_with_another(item):
    forget()
    first, second, rule = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    with transaction.atomic(), changes.chain(first, 2, rule):
        Issue.objects.filter(id=item.id).update(priority="high")
    with transaction.atomic(), changes.chain(second, 1):
        Issue.objects.filter(id=item.id).update(priority="low")
    item.name = "Changed by a person"
    item.save(update_fields=["name"])
    jobs_by_chain = {job.chain_id: job for job in waiting(item)}
    assert set(jobs_by_chain) == {first, second, None}
    assert (jobs_by_chain[first].depth, jobs_by_chain[first].rule_id) == (2, rule)
    assert jobs_by_chain[first].payload["depth"] == 2 and jobs_by_chain[first].payload["rule"] == str(rule)
    assert jobs_by_chain[second].rule_id is None
    assert jobs_by_chain[None].payload["columns"] == ["name"]


def test_the_chain_ends_with_its_block(item):
    forget()
    with transaction.atomic():
        with changes.chain(uuid.uuid4(), 1):
            pass
        Issue.objects.filter(id=item.id).update(priority="high")
    [job] = waiting(item)
    assert job.chain_id is None


def test_a_chain_is_taken_up_again_by_its_name(item):
    chain_id, rule = uuid.uuid4(), uuid.uuid4()
    assert changes.current() == ""
    with transaction.atomic(), changes.chain(chain_id, 3, rule):
        name = changes.current()
    for given, expected in ((name, (chain_id, 3, rule)), (changes.named(chain_id), (chain_id, 0, None)), ("", None)):
        forget()
        with changes.carry_on(given):
            Issue.objects.filter(id=item.id).update(priority="high" if given else "low")
            Issue.objects.filter(id=item.id).update(priority="none")
        [job] = waiting(item)
        change = changes.Change.from_payload(job.payload)
        assert change.chain == given
        assert expected is None or (change.chain_id, change.depth, change.rule_id) == expected


def test_a_lost_connection_is_told_as_it_is(item, monkeypatch):
    """A job tries again after it, and would not after another error."""
    back = connection.savepoint_rollback

    def lost(sid):
        monkeypatch.setattr(connection, "savepoint_rollback", back)
        raise OperationalError("still lost")

    with pytest.raises(OperationalError, match="^lost$"):
        with changes.carry_on(changes.named(uuid.uuid4())):
            monkeypatch.setattr(connection, "savepoint_rollback", lost)
            raise OperationalError("lost")
    assert changes.current() == ""


def test_a_chain_needs_a_transaction(monkeypatch):
    monkeypatch.setattr(connection, "in_atomic_block", False)  # as outside the test's own transaction
    with pytest.raises(RuntimeError):
        with changes.chain(uuid.uuid4(), 0):
            pass


def test_listeners_are_given_the_change(item, heard):
    forget()
    item.priority = "medium"
    item.save()
    item.name = "Banner sizes, final"
    item.save()
    jobs.run_due(seconds=5)
    [change] = heard
    assert change.issue_id == item.id
    assert {"priority", "name"} <= change.columns
    assert change.by_person and change.depth == 0 and not change.created and not change.deleted
    assert waiting(item) == []


def test_a_failing_listener_makes_the_report_run_again(item):
    forget()
    item.priority = "high"
    item.save()

    def broken(change):
        raise ValueError(f"cannot read {SECRET}")

    changes.listen(broken)
    try:
        jobs.run_due(seconds=5)
    finally:
        changes.stop_listening(broken)
    [job] = Job.objects.filter(kind=changes.KIND, payload__issue=str(item.id))
    assert job.state == Job.State.QUEUED and job.attempts == 1 and job.dedupe_key is None


def test_first_status_is_retained_for_coalesced_changes(item, project, heard):
    forget()
    before = item.state_id
    for state in ("started", "completed"):
        Issue.objects.filter(id=item.id).update(state=project.states[state])
    [job] = waiting(item)
    assert job.payload["old_state_id"] == str(before)
    seen = []

    def current(change):
        seen.append(jobs.current_job().id)

    changes.listen(current)
    try:
        assert jobs.run_job(job.id)
    finally:
        changes.stop_listening(current)
    assert seen == [job.id] and jobs.current_job() is None
    assert heard[-1].old_state_id == before


def test_reporting_failure_cannot_undo_the_user_save(item):
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("ALTER TABLE pz_core_job RENAME TO hidden_automation_job")
        Issue.objects.filter(pk=item.pk).update(priority="high")
        assert Issue.objects.get(pk=item.pk).priority == "high"
        transaction.set_rollback(True)
