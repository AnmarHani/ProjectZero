# SPDX-License-Identifier: AGPL-3.0-only

from types import SimpleNamespace


def current():
    """The organization's look. Returns fixed values until branding can be edited (TK-055)."""
    return SimpleNamespace(
        product_name="OrgDesk",
        primary_color=None,
        logo_light=None,
        logo_dark=None,
        support_label=None,
        support_target=None,
        version=0,
    )
