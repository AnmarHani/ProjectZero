# SPDX-License-Identifier: AGPL-3.0-only

from plane.db.models import Workspace


def the_workspace():
    """The organization has exactly one. `pz_bootstrap` creates it."""
    return Workspace.objects.select_related("owner").get()


def system_owner():
    """Owns the workspace and acts where no person does. It cannot sign in and is not a member of anything."""
    return the_workspace().owner
