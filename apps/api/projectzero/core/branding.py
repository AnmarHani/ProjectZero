# SPDX-License-Identifier: AGPL-3.0-only

"""The organization's name, logos, colour and links. Everything that shows them reads `current()`."""

from math import ceil
from pathlib import Path
from typing import NamedTuple

from django.core.files.base import ContentFile
from django.db import transaction

from projectzero.core import audit, svg_check
from projectzero.core.branding_models import BRANDING_ID, PRODUCT_NAME, Branding
from projectzero.core.errors import Invalid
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
ENTITY_TYPE = "PZ_BRANDING"
# What emails call the logo that is attached to them.
LOGO_CID = "projectzero-logo"
# The product's own logo with its name, and its sign alone, for an organization that has uploaded none.
OWN_LOGO = Path(__file__).parent.parent / "assets/logo.png"
OWN_MARK = OWN_LOGO.with_name("mark.png")
# Where people find the source code, unless the organization runs a changed version and names its own address.
SOURCE_URL = "https://github.com/AnmarHani/ProjectZero"


class Image(NamedTuple):
    data: bytes
    type: str


def current():
    """The saved look, or the one to start with."""
    return Branding.objects.filter(id=BRANDING_ID).first() or Branding()


def mail_logo(brand):
    """The logo for emails, which are white in both themes. Not an SVG, because Gmail and Outlook do not show those.
    None means that the email shows the name."""
    if logo := brand.logo_light:
        return logo if logo.attributes["type"] != SVG else None
    return OWN_LOGO if brand.product_name == PRODUCT_NAME and not brand.logo_dark else None


def photo_type(data):
    """Read from the first bytes. None for what is no PNG, JPEG or WebP."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def read_upload(upload):
    """The `Image` in an uploaded file. The name and the type that came with the file are not believed."""
    if upload.size > MB:
        size = ceil(upload.size * 10 / MB) / 10
        raise Invalid("logo_too_large", {"size": size, "limit": 1}, message_key="branding.logo_too_large")
    data = upload.read()
    if type := photo_type(data):
        return Image(data, type)
    if b"<svg" in data:
        svg_check.check(data)
        return Image(data, SVG)
    raise Invalid("logo_wrong_type", message_key="branding.logo_wrong_type")


def read_image(logo):
    """The `Image` of an uploaded file or of one of our own."""
    if isinstance(logo, Path):
        return Image(logo.read_bytes(), "image/png")
    return Image(read_file(logo), logo.attributes["type"])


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
