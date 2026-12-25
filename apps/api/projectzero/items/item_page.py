# SPDX-License-Identifier: AGPL-3.0-only

"""What the page of one item shows besides Plane's columns: its custom field values and its Meeting.

`org/views/item_view.py` asks through the two hooks below, after it has checked that the person may read the item and
has recorded a reading by emergency access. Nothing here asks that again, so nothing else may call it: every other
reader of values and Meetings asks `access.readable` first and leaves an item that is only lent out.
"""

from projectzero.core import hooks, i18n
from projectzero.core.permissions import PROJECT
from projectzero.items import field_access, item_values, meetings, values
from projectzero.items.meeting_models import Meeting
from projectzero.items.views.fields import _row


def fields_of(user_id, issue, emergency=False):
    """`{fields, values}`. A field is named only where the item has a value: the others belong to the project.

    Which fields the person may see is decided as everywhere else, by the roles they hold where the field belongs.
    A field limited to some roles stays hidden from somebody who reads the item without a role in its project.
    """
    place = {PROJECT: issue.project_id}
    visible = field_access.unrestricted_fields(place) if emergency else field_access.visible_fields(user_id, place)
    found = item_values.shown(user_id, values.read([issue.id], visible), visible)[issue.id]
    locale = i18n.current_locale()
    return {
        "fields": [
            _row(field, locale, can_edit=False, with_roles=False) for id, field in visible.items() if id in found
        ],
        "values": found,
    }


def meeting_of(issue):
    """The Meeting part as the web gets it, never to be changed here, or None."""
    row = Meeting.objects.filter(issue=issue).first()
    return row and meetings.shape(row, can_edit=False)


hooks.register("item_page_fields", fields_of)
hooks.register("item_page_meeting", meeting_of)
