# SPDX-License-Identifier: AGPL-3.0-only

"""Pictures in a form and files in its answers. Plane does not know this kind of file, so none of its addresses shows,
changes or deletes one."""

from functools import partial

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction
from django.http import HttpResponse
from django.utils.http import content_disposition_header

from projectzero.core import branding
from projectzero.core.errors import Invalid
from projectzero.forms.form_models import AnswerFile, Picture
from plane.db.models import FileAsset
from plane.utils.path_validator import sanitize_filename

ENTITY_TYPE = "PZ_FORM"
IMAGES = {"image/jpeg", "image/png", "image/gif", "image/webp", "image/heic", "image/heif", "image/bmp", "image/tiff"}
DOCUMENTS = {
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.ms-powerpoint",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "application/vnd.oasis.opendocument.text",
    "application/vnd.oasis.opendocument.spreadsheet",
    "application/vnd.oasis.opendocument.presentation",
    "application/rtf",
    "text/plain",
    "text/csv",
    "text/markdown",
}
KINDS = {"images": IMAGES, "documents": DOCUMENTS}


def most_bytes():
    """The proxy and the server take no more than this in one call, and the file is not all of the call."""
    return settings.FILE_SIZE_LIMIT - 64 * 1024


def _store(data, name, type):
    return FileAsset.objects.create(
        asset=ContentFile(data, name=name),
        attributes={"type": type, "name": name, "size": len(data)},
        size=len(data),
        entity_type=ENTITY_TYPE,
        is_uploaded=True,
    )


def _read(upload):
    if upload.size > most_bytes():
        megabytes = {"size": round(upload.size / branding.MB, 1), "limit": round(most_bytes() / branding.MB, 1)}
        raise Invalid("file_too_large", megabytes, message_key="forms.file_too_large")
    return upload.read()


def add_picture(form, upload):
    data = _read(upload)
    type = branding.photo_type(data)
    if type is None:
        raise Invalid("picture_wrong_type", message_key="forms.picture_wrong_type")
    return Picture.objects.create(form=form, asset=_store(data, f"picture.{branding.EXTENSIONS[type]}", type))


def copy_pictures(source, form):
    """{old ID: new ID}. Each form has its own, so that deleting one form leaves the other whole."""
    ids = {}
    for picture in source.pictures.select_related("asset"):
        asset = picture.asset
        copy = _store(branding.read_file(asset), asset.attributes["name"], asset.attributes["type"])
        ids[str(picture.id)] = str(Picture.objects.create(form=form, asset=copy).id)
    return ids


def add_file(form, item, person, upload):
    allowed = KINDS.get(item["kinds"]) or {*settings.ATTACHMENT_MIME_TYPES, *IMAGES, *DOCUMENTS}
    type = (upload.content_type or "").split(";")[0].strip().lower()
    data = _read(upload)
    # The browser says what it is. A picture is looked at, because it is shown as one.
    if type not in allowed or (
        item["kinds"] == "images" and type in branding.EXTENSIONS and not branding.photo_type(data)
    ):
        raise Invalid("file_wrong_type", message_key="forms.file_wrong_type")
    name = (sanitize_filename(upload.name) or "file")[-200:]
    return AnswerFile.objects.create(
        form=form, question=item["id"], person=person, name=name, asset=_store(data, name, type)
    )


def answer_with(asset, name, *, shown=False):
    """The file itself. Only a picture of a form is shown by the browser; what other people sent is saved."""
    type = asset.attributes["type"] if shown else "application/octet-stream"
    return HttpResponse(
        branding.read_file(asset),
        content_type=type,
        headers={
            "Content-Disposition": content_disposition_header(not shown, name),
            "Content-Security-Policy": "sandbox",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=3600" if shown else "no-store",
        },
    )


def forget(rows):
    """Delete these pictures or files of answers, and what is stored of them once the change is saved."""
    assets = FileAsset.all_objects.filter(id__in=list(rows.values_list("asset_id", flat=True)))
    for asset in assets:
        transaction.on_commit(partial(asset.asset.storage.delete, asset.asset.name), robust=True)
    # The rows that name them go with them.
    assets.delete()
