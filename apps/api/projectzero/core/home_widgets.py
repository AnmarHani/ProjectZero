# SPDX-License-Identifier: AGPL-3.0-only

"""Widgets of ours on Plane's Home. Each person switches them on and off and orders them among Plane's own.

    home_widgets.register("pz_shortcuts", visible_to=lambda user: True)

The web knows the same keys in `projectzero/home/widgets.ts`.
"""

from django.db.models import Max

from projectzero.core import branding
from plane.db.models.workspace import WorkspaceHomePreference

WIDGETS = {}
# Plane gives its own widgets 999 and less.
ABOVE_PLANES = 1000


def register(key, *, default_enabled=True, visible_to=None):
    """`visible_to(user)` decides whether a person has the widget at all."""
    WIDGETS[key] = default_enabled, visible_to or (lambda user: True)


def add_missing(user, workspace):
    """Give the person the widgets they do not have yet, above all others. Answers the keys they may not see."""
    visible = {key for key, (_, visible_to) in WIDGETS.items() if visible_to(user)}
    rows = WorkspaceHomePreference.objects.filter(user=user, workspace=workspace)
    if missing := visible.difference(rows.filter(key__in=visible).values_list("key", flat=True)):
        top = max(rows.aggregate(top=Max("sort_order"))["top"] or 0, ABOVE_PLANES)
        WorkspaceHomePreference.objects.bulk_create(
            [
                WorkspaceHomePreference(
                    user=user, workspace=workspace, key=key, is_enabled=WIDGETS[key][0], sort_order=top + place
                )
                # The one that was registered first comes first.
                for place, key in enumerate((key for key in reversed(WIDGETS) if key in missing), 1)
            ],
            ignore_conflicts=True,
        )
    return WIDGETS.keys() - visible


register("pz_shortcuts", visible_to=lambda user: bool(branding.current().home_shortcuts))
