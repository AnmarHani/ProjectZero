# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""File-backed dashboards use the same card addresses, computation and access checks as saved dashboards.

Each file answers one question. `ensure` writes it into the tables again after the file or the currency changed, because
nobody can edit these rows. Whoever starts a dashboard from a question gets a copy of one.
"""

import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5
from zlib import crc32

from django.db import transaction
from django.db.models import prefetch_related_objects

from projectzero.core import i18n
from projectzero.core.models import OrgSettings
from projectzero.ins import spec
from projectzero.ins.dashboard_models import Card, Dashboard
from projectzero.org import access

TEMPLATES = {
    path.stem: json.loads(path.read_text(encoding="utf-8"))
    for path in sorted(Path(__file__).with_suffix("").glob("*.json"))
}
IDS = {key: uuid5(NAMESPACE_URL, f"projectzero/dashboards/{key}") for key in TEMPLATES}


def offered(user_id):
    """The keys this person may know of. One about money exists only for who may read some project's money."""
    return [
        key
        for key, definition in TEMPLATES.items()
        if "needs" not in definition or access.places_with(user_id, definition["needs"])
    ]


def ensure():
    """Give every file and its widgets stable addresses. No viewer data goes in these rows."""
    currency = OrgSettings.get().currency
    # Fits the column for any file, and changes with the file.
    wanted = {
        key: crc32(json.dumps([definition, currency], sort_keys=True).encode()) >> 1
        for key, definition in TEMPLATES.items()
    }
    known = dict(Dashboard.objects.filter(ready_made_key__in=TEMPLATES).values_list("ready_made_key", "version"))
    for key in sorted(key for key in TEMPLATES if known.get(key) != wanted[key]):
        _write(key, wanted[key], currency)


@transaction.atomic
def _write(key, version, currency):
    definition = TEMPLATES[key]
    row = {
        "name_en": definition["name"]["en"],
        "name_ar": definition["name"]["ar"],
        "filters": definition["filters"],
        "version": version,
    }
    Dashboard.objects.get_or_create(ready_made_key=key, defaults={"id": IDS[key], **row, "version": 0})
    # Two processes that start together wait for each other here.
    dashboard = Dashboard.objects.select_for_update().get(ready_made_key=key)
    if dashboard.version == version:
        return
    for name, value in row.items():
        setattr(dashboard, name, value)
    dashboard.save()
    dashboard.cards.all().delete()
    Card.objects.bulk_create(
        Card(
            id=uuid5(dashboard.id, card["key"]),
            dashboard=dashboard,
            kind=card["kind"],
            title=card["title"]["en"],
            spec=spec.check(card["kind"], _in_currency(card["spec"], currency)),
            layout=dict(zip("xywh", card["at"], strict=True)),
        )
        for card in definition["cards"]
    )


def _in_currency(body, currency):
    return body | {"currency": currency} if body["source"] == "project_budgets" else body


def localize(dashboard):
    """Use the reader's language for the screen, a copy and the PDF, without updating shared rows."""
    if not dashboard.ready_made_key:
        return
    definition = TEMPLATES[dashboard.ready_made_key]
    dashboard.description = said(definition["line"])
    titles = {uuid5(dashboard.id, card["key"]): card["title"] for card in definition["cards"]}
    prefetch_related_objects([dashboard], "cards")
    for card in dashboard.cards.all():
        if card.id in titles:
            card.title = said(titles[card.id])


def said(names):
    return i18n.label(names["en"], names["ar"], i18n.current_locale())


def about(key):
    """What the page of all dashboards says about a ready-made one: its place there and the question it answers."""
    definition = TEMPLATES[key]
    return {"order": definition["order"], "group": definition["group"], "question": said(definition["question"])}
