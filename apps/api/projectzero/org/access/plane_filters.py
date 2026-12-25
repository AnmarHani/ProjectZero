# SPDX-License-Identifier: AGPL-3.0-only

"""What Plane may tell a person about an item in another project than the one they look at.

Plane's files ask through `core.hooks`, because its own tests run without our apps. The queue of a department stays
closed here even to someone with emergency access: requests are read at our own addresses.
"""

from itertools import chain
from uuid import UUID

from crum import get_current_user
from django.db.models import Case, CharField, Manager, Q, Value, When

from projectzero.core import hooks, i18n
from projectzero.core.permissions import PROJECT, PROJECT_READ
from projectzero.org import changes
from projectzero.org.access import places
from projectzero.org.access.read import emergency_access, places_with
from plane.db.models import Issue, IssueActivity, Project, User
from plane.db.models.issue import IssueRelationChoices

# What changed in an entry of Plane's history that holds the number of another item. The removal of a relation has None
# when the request did not say of which kind it was.
NAMES_AN_ITEM = {None, "parent", *chain(*IssueRelationChoices._RELATION_PAIRS)}
CHANGED = ("old_value", "new_value", "old_identifier", "new_identifier")


@changes.once_per_request
def _open(user_id):
    """The IDs of the projects that the person may read, and of single items lent to them."""
    projects = {place[PROJECT] for place in places_with(user_id, PROJECT_READ)}
    lent = emergency_access(user_id).filter(issue__project__in=places.projects())
    return projects, set(lent.values_list("issue", flat=True))


def visible_issues(queryset, user):
    """Those of the items that the person can open."""
    projects, items = _open(user.id)
    return queryset.filter(Q(project__in=projects) | Q(id__in=items))


def visible_ids(ids, user):
    return set(visible_issues(Issue.objects.filter(id__in=ids), user).values_list("id", flat=True))


def all_visible(ids, user):
    """False also when one of the items does not exist. The person may not learn which of the two it is."""
    return len(visible_ids(ids, user)) == len({str(id) for id in ids})


def visible_relations(relations):
    """Those with two items that the person who asks can open. It costs no query for each relation or list of them."""
    user = get_current_user()
    if user is None:
        return []
    projects, items = _open(user.id)
    return [
        relation
        for relation in (relations.all() if isinstance(relations, Manager) else relations)
        if all(item.project_id in projects or item.id in items for item in (relation.issue, relation.related_issue))
    ]


def visible_activity(activity, user):
    """These rows of Plane's history as the person may read them.

    Plane writes a new relation into the history of both items, each time under the project of the first one.
    """
    projects, _ = _open(user.id)
    rows = [row for row in activity if row.project_id in projects]
    hide_private_items([vars(row) for row in rows], user)
    # Nor the files of fields that the person may not see.
    return hooks.call("without_hidden_files", rows, user, default=rows)


def hide_private_items(entries, user):
    """Take the number and the ID of every other item that the person cannot open out of these entries of Plane's
    history. They are dicts, as Plane's serializer returns them or with the columns of the table."""
    named = []
    for entry in entries:
        if entry.get("field", "comment") not in NAMES_AN_ITEM:
            continue
        for side in ("old", "new"):
            if entry[f"{side}_value"]:
                # The ID of the item at the other end of a relation is always in the old one.
                key = f"{side}_identifier" if entry[f"{side}_identifier"] else "old_identifier"
                named.append((entry, f"{side}_value", key, entry[key] and str(entry[key])))
    if not named:
        return

    items = visible_issues(Issue.all_objects.filter(id__in={id for *_, id in named if id}), user)
    visible = {str(id) for id in items.values_list("id", flat=True)}
    codes = set(Project.objects.filter(id__in=_open(user.id)[0]).values_list("identifier", flat=True))
    for entry, value, key, id in named:
        # When a relation is removed, Plane gives the item at the other end its own ID here. The number is right.
        if not id or id == str(entry.get("issue") or entry.get("issue_id")):
            is_visible = entry[value].rpartition("-")[0] in codes
        else:
            is_visible = id in visible
        if not is_visible:
            entry[value], entry[key] = i18n.t("access.private_item", i18n.locale_of(user)), None


def hide_in_told(told, user):
    """The same for the `data` of notices in Plane's inbox and its emails, each with a copy of an entry."""
    kept = [data for data in told if data and data.get("issue_activity")]
    # The copy for an email about a mention has "mention" in place of what changed.
    unnamed = [data["issue_activity"]["id"] for data in kept if data["issue_activity"].get("field") == "mention"]
    fields = dict(IssueActivity.objects.filter(id__in=unnamed).values_list("id", "field")) if unnamed else {}
    copies = []
    for data in kept:
        # Plane writes the text "None" where the entry has nothing.
        copy = {key: None if value == "None" else value for key, value in data["issue_activity"].items()}
        if copy.get("field") == "mention":
            copy["field"] = fields.get(UUID(copy["id"]), "comment")
        copies.append(dict.fromkeys(CHANGED) | copy | {"issue": data["issue"]["id"]})
    before = [copy.copy() for copy in copies]
    hide_private_items(copies, user)
    for data, copy, old in zip(kept, copies, before):
        data["issue_activity"] |= {key: copy[key] for key in CHANGED if copy[key] != old[key]}


def hide_before_telling(rows):
    """What Plane is about to save for its inbox and its emails, one row for each entry and receiver."""
    told = {}
    for row in rows:
        told.setdefault(str(row.receiver_id), []).append(row.data)
    for user in User.objects.filter(id__in=told):
        hide_in_told(told[str(user.id)], user)


def name_private(queryset, user):
    """The items, each with `pz_instead`: the words for its number when the person cannot open it, otherwise None."""
    projects, items = _open(user.id)
    instead = Value(i18n.t("access.private_item", i18n.locale_of(user)))
    opened = When(Q(project__in=projects) | Q(id__in=items), then=None)
    return queryset.annotate(pz_instead=Case(opened, default=instead, output_field=CharField()))
