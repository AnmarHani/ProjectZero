# SPDX-License-Identifier: AGPL-3.0-only

"""The approval steps of a request type, in order. They are part of its draft and its versions."""

from orgdesk.org import people
from orgdesk.org.models import Group

MOST_STEPS, MOST_APPROVERS = 10, 50
RULES = ("all", "any")
# Who they are depends on the request: the manager of the requester, or of the department that is asked.
ROLES = ("requester_manager", "department_manager")


def missing(steps):
    """What keeps the steps from being published, as a code and the key of the step."""
    there = {
        "person": {str(id) for id in people.active().filter(id__in=_ids(steps, "person")).values_list("id", flat=True)},
        "group": {str(id) for id in Group.objects.filter(id__in=_ids(steps, "group")).values_list("id", flat=True)},
    }
    for step in steps:
        if not any(text.strip() for text in step["name"].values()):
            yield {"code": "step_without_name", "key": step["key"]}
        if not step["approvers"]:
            yield {"code": "step_without_approver", "key": step["key"]}
        if any(one["kind"] in there and one["id"] not in there[one["kind"]] for one in step["approvers"]):
            yield {"code": "approver_gone", "key": step["key"]}


def _ids(steps, kind):
    return [approver["id"] for step in steps for approver in step["approvers"] if approver["kind"] == kind]
