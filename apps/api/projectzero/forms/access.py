# SPDX-License-Identifier: AGPL-3.0-only

"""Who may do what with a form.

Its owner may do everything. Editors change the questions and the settings, and readers only read. All three read the
answers, and nobody else does, org admins included. Of a form whose owner has left, an admin sees the name and may
become its owner, with a reason that the audit log keeps.
"""

from django.db.models import Q

from projectzero.core import audit, i18n
from projectzero.core.errors import NotFound, Refused
from projectzero.core.permissions import ORG_SETTINGS_MANAGE, ORGANIZATION
from projectzero.forms.form_models import Form
from projectzero.org import access, audience, service_accounts
from projectzero.org.access import reach, usage

# The settings that say who answers and what is kept of them.
LOGGED = ("who", "anonymous", "once", "change", "opens_at", "closes_at", "most", "copy")
audit.register_action("form.published", "form")
audit.register_action("form.opened", "form")
audit.register_action("form.closed", "form")
audit.register_action("form.settings_changed", "form", keys=LOGGED)
audit.register_action("form.shared", "form", keys=("answers_of", "edits_form", "answers_form"))
audit.register_action("form.taken_over", "form", keys=("owner",))
audit.register_action("form.deleted", "form", keys=("rows",))
audit.register_action("form.answers_deleted", "form", keys=("rows",))
audit.register_action("form.answers_exported", "form", keys=("rows", "format"))


def visible_to(user_id):
    audiences = audience.audiences_of(user_id)
    return Form.objects.filter(Q(owner=user_id) | Q(edit_audience__in=audiences) | Q(read_audience__in=audiences))


@service_accounts.register_owned("forms")
def _own(account_id):
    return Form.objects.filter(owner=account_id).exists()


def without_owner(user_id):
    """For whoever manages the settings of the organization."""
    if not access.can(user_id, ORG_SETTINGS_MANAGE, {ORGANIZATION: True}):
        return Form.objects.none()
    return Form.objects.filter(Q(owner=None) | Q(owner__is_active=False)).exclude(
        id__in=visible_to(user_id).values("id")
    )


def get_for(user_id, form_id, *, lock=False, change=False, own=False):
    """A form the person may not see does not exist for them. `change` and `own` ask for more than reading."""
    rows = visible_to(user_id)
    if lock:
        # `sharing.find` says why nothing is read along with it.
        rows = Form.objects.select_for_update(of=("self",), no_key=True).filter(id__in=rows.values("id"))
    else:
        rows = rows.select_related("owner", "live")
    form = rows.filter(id=form_id).first()
    if form is None:
        raise NotFound()
    if own and form.owner_id != user_id:
        raise Refused("owner_only", message_key="forms.owner_only")
    if change and not can_edit(user_id, form):
        raise Refused("view_only", message_key="forms.view_only")
    return form


def can_edit(user_id, form):
    return form.owner_id == user_id or form.edit_audience_id in audience.audiences_of(user_id)


@usage.register_source
def _uses(team):
    """One line for each kind of list. Which forms they are is for those who see them."""
    for name in ("edit", "read", "answer"):
        column = "audience" if name == "answer" else f"{name}_audience"
        if Form.objects.filter(**{f"{column}__entries__team": team}).exists():
            yield {"kind": "form", "place": {ORGANIZATION: True}, "role": i18n.t(f"forms.team_can.{name}")}


def _reads(user_id):
    return {
        reach.Part("form_answers", str(id), (ORGANIZATION, True))
        for id in visible_to(user_id).values_list("id", flat=True)
    }


reach.register_provider("forms", _reads)
