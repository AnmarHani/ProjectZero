# SPDX-License-Identifier: AGPL-3.0-only

"""The files of File fields, where Plane shows the attachments of an item.

A File field holds one of the attachments of its item. When the field is limited to some roles, its file is left out
for everyone who may not see the field: from the attachment list and `?expand=issue_attachments`, from every address
of the file itself (`org/gate/files.py`, which answers as for a file that does not exist), from the history of the item
and of a person, from the inbox, from our export and from the page of emergency access. A file that another field holds,
one that the person may see, stays visible. The limit is read at each request, so a field that becomes limited hides
its files from then on.

When a value of a limited field lets go of its file and no other value holds it, the file is deleted, as Plane deletes
an attachment, and its name is taken out of the history and the inbox. Otherwise everybody would see it there again.
"""

from crum import get_current_user
from django.utils import timezone

from projectzero.core import hooks
from projectzero.items import field_access, values
from projectzero.items.field_models import Field
from plane.db.models import FileAsset, IssueActivity, Notification

ATTACHMENT = "attachment"


def hidden_files(user_id, *, issues=None, files=None):
    """The IDs, as text, of the files on these items or with these IDs that the person may not see. `user_id` is None
    for somebody who is not signed in."""
    held = values.files_held(issues=issues, files=files)
    if not held:
        return set()
    rows = Field.objects.filter(id__in={field_id for _, field_id in held}).select_related("item_type")
    seen = {field.id for field in rows.prefetch_related("roles") if _may_see(user_id, field)}
    shown = {file_id for file_id, field_id in held if field_id in seen}
    return {str(file_id) for file_id, _ in held if file_id not in shown}


def visible_files(files, user=None):
    """A query of Plane's files without those that the person, by default the one who asks, may not see."""
    hidden = hidden_files(_id(user or get_current_user()), files=files.values("id"))
    return files.exclude(id__in=hidden) if hidden else files


def is_hidden(user, file_id):
    return str(file_id) in hidden_files(_id(user), files=[file_id])


def without_hidden_history(entries, user):
    """These entries of Plane's history, as dicts or as rows, without those that add a file the person may not see.
    The entry of a deletion names no file."""
    named = {_file_of(entry) for entry in entries} - {None}
    hidden = hidden_files(_id(user), files=list(named)) if named else set()
    if not hidden:
        return entries
    return [entry for entry in entries if _file_of(entry) not in hidden]


def blank_hidden_notices(rows, user):
    """Notices of Plane's inbox, as dicts, about a file that the person may not see any more: it was told of the file
    while it was an ordinary attachment. The notice stays, without the name and the ID of the file."""
    told = [(row, activity) for row in rows if (activity := ((row.get("data") or {}).get("issue_activity") or {}))]
    named = {_file_of(activity) for _, activity in told} - {None}
    hidden = hidden_files(_id(user), files=list(named)) if named else set()
    for _, activity in told:
        if _file_of(activity) in hidden:
            activity["new_value"], activity["new_identifier"] = "", None
    return rows


def limited(pairs):
    """Of these `(file_id, field_id)`, the files whose field keeps some people from seeing them."""
    rows = Field.objects.filter(id__in={field_id for _, field_id in pairs}).prefetch_related("roles")
    closed = {field.id for field in rows if field_access.limits_seeing(field)}
    return {file_id for file_id, field_id in pairs if field_id in closed}


def let_go(file_ids):
    """Delete those of these files that no value holds any more, and take their names out of the history and the
    inbox."""
    held = {file_id for file_id, _ in values.files_held(files=list(file_ids))}
    gone = [file_id for file_id in file_ids if file_id not in held]
    if not gone:
        return
    FileAsset.objects.filter(id__in=gone).update(is_deleted=True, deleted_at=timezone.now())
    # With the ID of the file somebody could bring it back.
    IssueActivity.objects.filter(field=ATTACHMENT, new_identifier__in=gone).update(new_value="", new_identifier=None)
    notices = Notification.objects.filter(
        data__issue_activity__field=ATTACHMENT, data__issue_activity__new_identifier__in=[str(id) for id in gone]
    )
    for notice in notices:
        notice.data["issue_activity"] |= {"new_value": "", "new_identifier": None}
        notice.save(update_fields=["data"])


@values.on_files_dropped
def _dropped(pairs):
    let_go(limited(pairs))


def _file_of(entry):
    """The ID of the file that an entry of Plane's history adds, as text, or None."""
    get = entry.get if isinstance(entry, dict) else lambda name: getattr(entry, name, None)
    return str(get("new_identifier")) if get("field") == ATTACHMENT and get("new_identifier") else None


def _may_see(user_id, field):
    if user_id is None:
        return not field_access.limits_seeing(field)
    return field_access.may_see_values(user_id, field)


def _id(user):
    return getattr(user, "id", None)


hooks.register("visible_files", visible_files)
hooks.register("is_file_hidden", is_hidden)
hooks.register("without_hidden_files", without_hidden_history)
hooks.register("blank_hidden_file_notices", blank_hidden_notices)
