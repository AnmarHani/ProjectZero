# SPDX-License-Identifier: AGPL-3.0-only

"""Plane's filter backend, which also reads conditions on custom fields, relative dates, `@me` and `@my_department`."""

from functools import cached_property, reduce
from operator import and_, or_
from uuid import UUID

from django.db.models import Exists, OuterRef, Q
from rest_framework.exceptions import ValidationError

from projectzero.items import field_access, status_sets
from projectzero.items.query import conditions, dynamic, tree
from plane.db.models import IssueAssignee, Project
from plane.utils.filters.filter_backend import ComplexFilterBackend

# The keys of Plane's people filters that take `@me` and `@my_department`, and the filter each one becomes.
PEOPLE = {
    f"{name}{lookup}": f"{name}__in"
    for name in ("assignee_id", "created_by_id", "subscriber_id", "mention_id")
    for lookup in ("", "__exact", "__in")
}
# Plane's date columns that take a relative day, and whether each holds a time.
RELATIVE = {
    "start_date__relative": False,
    "target_date__relative": False,
    "created_at__relative": True,
    "updated_at__relative": True,
    "completed_at__relative": True,
}
_PLANE = object()


class PzFilterBackend(ComplexFilterBackend):
    """Chosen by Plane's lists for each request through the hook `filter_backend` (patch P6), and used by `query`.

    Plane left two hooks for custom fields, `_transform_field_name_for_validation` and `_preprocess_leaf_conditions`.
    Neither is told who asks, and neither can return a `Q`, which an `EXISTS` on the value table needs. So the two
    methods that call them are overridden. Plane still checks the structure and the depth, and evaluates the groups.

    A condition on a custom field that the person may not see is dropped, as if it had never been written. A deleted,
    hidden or limited field, one of another project and one that never existed are treated alike, so that the answer
    cannot tell them apart.
    """

    def __init__(self, user_id=None, project_id=None):
        self.user_id, self.project_id = user_id, project_id
        self.ignored = []
        self._ours, self._paths = {}, {}

    def filter_queryset(self, request, queryset, view, filter_data=None):
        if request is not None:
            self.user_id, self.project_id = request.user.id, view.kwargs.get("project_id")
        return super().filter_queryset(request, queryset, view, filter_data)

    @cached_property
    def _fields(self):
        """Those that the person may filter by. Whether they may open the project is asked by the view."""
        if self.project_id:
            return field_access.visible_fields(self.user_id, {"project": self.project_id})
        return field_access.visible_everywhere(self.user_id)

    def _validate_fields(self, filter_data, view):
        """Plane allows its own keys. Ours are also read here, each once, so that a refusal can name its path."""
        found = list(tree.conditions(filter_data))
        if len(found) > tree.MOST_CONDITIONS:
            raise _refused("too_many_conditions", "", f"A filter holds at most {tree.MOST_CONDITIONS} conditions")
        plane = set(view.filterset_class.base_filters)
        for path, leaf, key, value in found:
            self._paths[id(leaf)] = tree.dotted(*path)
            try:
                built = self._read(key, value, plane)
            except conditions.Bad as bad:
                raise _refused(bad.code, tree.dotted(*path, key)) from None
            if built is not _PLANE:
                self._ours[id(leaf), key] = built

    def _read(self, key, value, plane):
        """A `Q`, None for a dropped condition, a dict for Plane's filters, or `_PLANE` to keep it as-is."""
        if key in {"state_group", "state_group__in", "state_group__exact"}:
            return status_sets.group_filter(conditions.listed(value))
        if key in {"team", "team__exact", "team__in", "team_id", "team_id__exact", "team_id__in"}:
            try:
                ids = [UUID(part) for part in conditions.listed(value)]
            except ValueError:
                raise conditions.Bad(conditions.VALUE) from None
            return Q(pz_team_work__team_id__in=ids)
        if key in {"team__isnull", "team_id__isnull"}:
            return Q(pz_team_work__isnull=conditions.flag(value))
        if effort := conditions.EFFORT.fullmatch(key):
            return conditions.on_effort(effort[1], value)
        if key in {"client", "client__exact", "client__in"}:
            try:
                ids = [UUID(part) for part in conditions.listed(value)]
            except ValueError:
                raise conditions.Bad(conditions.VALUE) from None
            # Not joined: a project done for two of them would give each of its tasks twice.
            return Q(project_id__in=Project.objects.filter(pz_clients__client_id__in=ids).values("id"))
        if key == "client__isnull":
            without = Project.objects.filter(pz_clients=None).values("id")
            return Q(project_id__in=without) if conditions.flag(value) else ~Q(project_id__in=without)
        if custom := conditions.KEY.fullmatch(key):
            field = self._fields.get(custom[1])
            if field is None:
                if key not in self.ignored:
                    self.ignored.append(key)
                return None
            return conditions.condition(field, custom[2], value, self.user_id)
        if key in RELATIVE:
            # Not Plane's `__range`, which compares the dates of UTC: a day is one of the organization's time zone.
            return dynamic.within(key.removesuffix("__relative"), *conditions.relative(value), instants=RELATIVE[key])
        if key == "assignee_id__isnull" and "assignee_id" in plane:
            # A deleted assignment must not hide a task that is waiting for a person.
            assigned = Q(Exists(IssueAssignee.objects.filter(issue_id=OuterRef("pk"), deleted_at__isnull=True)))
            return ~assigned if conditions.flag(value) else assigned
        if key not in plane:
            raise conditions.Bad(conditions.FIELD)
        if key in PEOPLE and isinstance(value, str | list) and not dynamic.TOKENS.isdisjoint(conditions.listed(value)):
            people = dynamic.people(conditions.listed(value), self.user_id)
            # Plane's CSV UUIDInFilter reads one comma-separated string, and treats empty as no filter at all.
            return {PEOPLE[key]: ",".join(str(id) for id in people)} if people else Q(pk__in=[])
        return _PLANE

    def _evaluate_node(self, node, view, queryset):
        """Evaluate groups ourselves so a group whose conditions were all dropped is dropped too (returning None rather
        than Plane's empty `Q()`), and uppercase operators like `{"OR": …}` behave identically to lowercase."""
        if not isinstance(node, dict):
            return None
        if key := tree.operator(node):
            word, children = key.lower(), node[key]
            if word == "not":
                child_q = self._evaluate_node(children, view, queryset) if isinstance(children, dict) else None
                return None if child_q is None else ~child_q
            if not isinstance(children, list) or not children:
                return None
            parts = [q for child in children if (q := self._evaluate_node(child, view, queryset)) is not None]
            return reduce(or_ if word == "or" else and_, parts) if parts else None
        return self._build_leaf_q(node, view, queryset)

    def _build_leaf_q(self, leaf_conditions, view, queryset):
        parts, plane = [], [{}]
        for key, value in leaf_conditions.items():
            built = self._ours.get((id(leaf_conditions), key), _PLANE)
            if built is _PLANE:
                plane[0][key] = value
            elif isinstance(built, dict):
                plane.append(built)
            elif built is not None:
                parts.append(built)
        for each in filter(None, plane):
            try:
                parts.append(super()._build_leaf_q(each, view, queryset))
            except ValidationError as error:
                error.detail["path"] = self._paths[id(leaf_conditions)]
                raise
        return reduce(and_, parts) if parts else None


def _refused(code, path, message=None):
    """Plane's body of a refusal, with the path of the condition."""
    message = message or ("Invalid filter parameters" if code == conditions.VALUE else "Filtering on it is not allowed")
    return ValidationError({"message": message, "code": code, "path": path})
