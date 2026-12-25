# SPDX-License-Identifier: AGPL-3.0-only

"""Accounts that programs work with."""

from projectzero.org import changes, service_accounts


def make(responsible, name="Shop", purpose="Orders from the shop", by=None):
    """The user of a new service account, which has no access yet."""
    with changes.change(by or responsible) as ch:
        return service_accounts.make(ch, name=name, purpose=purpose, responsible=responsible).user
