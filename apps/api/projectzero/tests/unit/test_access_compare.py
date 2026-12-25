# SPDX-License-Identifier: AGPL-3.0-only

"""The comparison of everybody's access before and after a change of the rule. The migration to the one
rule is tested with it in `test_one_rule_migration.py`."""

import pytest
from django.core.management import CommandError, call_command

from projectzero.org.access import compare
from projectzero.org.access.compare import Row
from projectzero.tests.desk import desk  # noqa: F401
from projectzero.tests.give import give, take

pytestmark = [pytest.mark.unit, pytest.mark.feature("access")]

READ_ALL = "dept.requests.read_all"


@pytest.mark.django_db
def test_the_command_names_who_gained_since_its_snapshot(desk, capsys):  # noqa: F811
    with pytest.raises(CommandError, match="empty"):
        call_command("pz_access_compare")
    call_command("pz_access_compare", "--take")
    call_command("pz_access_compare")
    assert "No row gained" in capsys.readouterr().out
    grant = give(desk.sara, "manager", {"department": desk.it.id})
    with pytest.raises(CommandError, match="Sara: manages IT"):
        call_command("pz_access_compare")
    take(grant)
    call_command("pz_access_compare")


class TestDifferences:
    """Rows written by hand. The vectors of the design are in the test of the migration."""

    def test_a_manager_who_read_everything_may_take_it(self):
        before = {Row("sara", "permission", "department:it", READ_ALL)}
        after = before | {Row("sara", "resolves", "laptop", "it")}
        assert compare.differences(before, after) == ([], [])

    def test_reading_another_department_is_not_enough(self):
        before = {Row("mona", "permission", "department:it", READ_ALL)}
        after = before | {Row("mona", "resolves", "salary", "hr")}
        assert compare.differences(before, after).gains == [Row("mona", "resolves", "salary", "hr")]

    def test_a_higher_level_is_a_gain_and_a_lower_one_a_loss(self):
        before = {Row("dana", "project", "web", "5"), Row("dana", "project", "app", "20")}
        after = {Row("dana", "project", "web", "15"), Row("dana", "project", "app", "5")}
        gains, losses = compare.differences(before, after)
        assert gains == [Row("dana", "project", "web", "15")]
        assert losses == [Row("dana", "project", "app", "20")]

    @pytest.mark.parametrize("kind", ["request", "requests_to", "manages", "field"])
    def test_anything_new_that_opens_is_a_gain(self, kind):
        assert compare.differences(set(), {Row("dana", kind, "x")}).gains == [Row("dana", kind, "x")]

    def test_a_permission_is_lost_when_it_is_held_neither_there_nor_below(self):
        before = {Row("yusuf", "permission", "department:it", "dept.requests.resolve")}
        below = {"department:it": {"type:laptop"}}.get
        on_a_type = {Row("yusuf", "permission", "type:laptop", "dept.requests.resolve")}
        assert compare.differences(before, on_a_type, lambda place: below(place, ())) == ([], [])
        assert compare.differences(before, set(), lambda place: below(place, ())).losses == list(before)
        assert compare.differences(set(), on_a_type).gains == [], "a key opens nothing by itself"
