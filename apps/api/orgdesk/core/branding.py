# SPDX-License-Identifier: AGPL-3.0-only

"""The organization's name, logos, colour and links. Everything that shows them reads `current()`."""

from math import ceil
from typing import NamedTuple

from django.core.files.base import ContentFile
from django.db import transaction

from orgdesk.core import audit, svg_check
from orgdesk.core.branding_models import BRANDING_ID, Branding
from orgdesk.core.errors import Invalid
from plane.db.models import FileAsset

IMAGES = ("logo_light", "logo_dark", "favicon")
LOGGED = ("product_name", "primary_color", "help_links", "home_shortcuts")
# Of these the log only tells whether there is one.
UNLOGGED = ("support_label", "support_target", *IMAGES)

audit.register_action("branding.changed", "organization", keys=(*LOGGED, *UNLOGGED))

MB = 1024 * 1024
SVG = "image/svg+xml"
EXTENSIONS = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", SVG: "svg"}
# Plane does not know this kind of file, so none of its addresses shows, changes or deletes one.
ENTITY_TYPE = "OD_BRANDING"
# What emails call the logo that is attached to them.
LOGO_CID = "orgdesk-logo"


class Image(NamedTuple):
    data: bytes
    type: str


def current():
    """The saved look, or the one to start with."""
    return Branding.objects.filter(id=BRANDING_ID).first() or Branding()


def mail_logo(brand):
    """The logo for emails, which are white in both themes. Not an SVG, because Gmail and Outlook do not show those."""
    logo = brand.logo_light
    return logo if logo and logo.attributes["type"] != SVG else None


def read_upload(upload):
    """The `Image` in an uploaded file. The name and the type that came with the file are not believed."""
    if upload.size > MB:
        size = ceil(upload.size * 10 / MB) / 10
        raise Invalid("logo_too_large", {"size": size, "limit": 1}, message_key="branding.logo_too_large")
    data = upload.read()
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return Image(data, "image/png")
    if data.startswith(b"\xff\xd8\xff"):
        return Image(data, "image/jpeg")
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return Image(data, "image/webp")
    if b"<svg" in data:
        svg_check.check(data)
        return Image(data, SVG)
    raise Invalid("logo_wrong_type", message_key="branding.logo_wrong_type")


def read_file(asset):
    with asset.asset.open("rb") as file:
        return file.read()


@transaction.atomic
def update(actor, values):
    """Save checked values by field name, with an `Image` or None for a file. What is left out stays as it is."""
    Branding.objects.get_or_create(id=BRANDING_ID)
    brand = Branding.objects.select_for_update().get(id=BRANDING_ID)
    before = {key: getattr(brand, key) for key in values if getattr(brand, key) != values[key]}
    if before:
        for key in before:
            value = values[key]
            setattr(brand, key, _store(key, value) if isinstance(value, Image) else value)
        brand.version += 1
        brand.save()
        FileAsset.objects.filter(id__in=[before[key].id for key in IMAGES if before.get(key)]).delete()
        after = {key: values[key] for key in before}
        audit.record("branding.changed", actor=actor, target_id=brand.id, before=_logged(before), after=_logged(after))
    return brand


def _store(key, image):
    return FileAsset.objects.create(
        asset=ContentFile(image.data, name=f"{key}.{EXTENSIONS[image.type]}"),
        attributes={"type": image.type},
        size=len(image.data),
        entity_type=ENTITY_TYPE,
        is_uploaded=True,
    )


def _logged(values):
    return {key: bool(value) if key in UNLOGGED else value for key, value in values.items()}
