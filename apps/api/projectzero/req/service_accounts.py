# SPDX-License-Identifier: AGPL-3.0-only

"""What service accounts have sent opens to whoever looks after it, see `visibility`."""

from django.db.models import Q

from projectzero.core import hooks
from projectzero.org import service_accounts
from projectzero.org.access import reach
from projectzero.org.models import ServiceAccount
from projectzero.req.models import Request


def _senders(rows):
    """The IDs of the service accounts among those who sent one of these requests."""
    accounts = ServiceAccount.objects.values("user")
    return set(rows.filter(submitted_by__in=accounts).values_list("submitted_by", flat=True).distinct())


def _sent():
    return Request.objects.system("whether an account has sent anything").filter(submitted_at__isnull=False)


def _looks_after(user_id):
    """Of those they are responsible for. Whoever manages service accounts looks after the others by that right."""
    mine = ServiceAccount.objects.filter(responsible=user_id).values("user")
    return {reach.Part("looks_after", id) for id in _senders(_sent().filter(submitted_by__in=mine))}


hooks.register("account_has_sent", lambda account_id: _sent().filter(submitted_by=account_id).exists())


@service_accounts.register_owned("requests")
def _own(account_id):
    """Its drafts too, which nobody else reads."""
    own = Q(submitted_by=account_id) | Q(requester=account_id)
    return Request.objects.system("whether an account has written anything").filter(own).exists()


reach.register_provider("looks_after", _looks_after)


@service_accounts.register_seen
def _seen(user_id):
    return _senders(Request.objects.visible_to(user_id))
