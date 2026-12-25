# SPDX-License-Identifier: AGPL-3.0-only

"""The files of a request, in Plane's own rows and storage.

A file is an answer to a question of the form, stands on the request itself, or belongs to a comment. The browser sends
it straight to the storage with an address that is valid for a while. Before it is looked at here, it is moved to where
no such address leads, so that nobody can exchange what others have read or approved. Nobody but its sender knows of it
until it is an answer, on the request, or in a comment that was sent. Whether a person may open one is asked in
`projectzero.req.service.files`.
"""

import re
import uuid
from datetime import timedelta

from botocore.exceptions import ClientError
from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from projectzero.core import jobs
from projectzero.items import values
from plane.db.models import FileAsset
from plane.settings.storage import S3Storage
from plane.utils.path_validator import sanitize_filename

MOST_BYTES, MOST_FILES = 25 * 1024 * 1024, 20
LONGEST_NAME = 200
# How long the address for sending one is good.
SENDING = timedelta(hours=1)
# The storage and the browser are told nothing about the content: neither may ever open one as a page.
MIME = "application/octet-stream"

ATTACHMENT = FileAsset.EntityTypeContext.ISSUE_ATTACHMENT
IN_COMMENT = FileAsset.EntityTypeContext.COMMENT_DESCRIPTION

# What a browser or a computer runs instead of showing it.
RUNS = frozenset(
    "html htm xhtml xht shtml mhtml mht svg svgz xsl xslt hta js mjs cjs jse vbs vbe wsf wsh swf php "
    "exe dll com scr pif cpl msi msp msix bat cmd ps1 psm1 sh bash app apk jar deb rpm dmg pkg lnk reg url".split()
)
_HEAD = 4096
_PROGRAM = (
    *(b"MZ", b"\x7fELF", b"#!", b"\xca\xfe\xba\xbe", b"\xfe\xed\xfa\xce", b"\xfe\xed\xfa\xcf"),
    *(b"\xce\xfa\xed\xfe", b"\xcf\xfa\xed\xfe", b"CWS\x05", b"CWS\x06", b"FWS\x05", b"FWS\x06"),
)
_PAGE = re.compile(r"<\s*(!doctype\s+(html|svg)|html|head|body|script|iframe|object|embed|(\w+:)?svg)\b", re.IGNORECASE)
# They turn the letters of a name around, so that a program looks like a picture.
_TURNS = re.compile("[\u202a-\u202e\u2066-\u2069]")


def limit():
    """How many bytes one file may have here."""
    return min(MOST_BYTES, settings.FILE_SIZE_LIMIT)


def limits():
    """For the page, which says so before anything is sent."""
    return {"most": MOST_FILES, "bytes": limit(), "refused": sorted(RUNS)}


def clean_name(raw):
    """The name to show and to save it under, or None."""
    name = sanitize_filename(_TURNS.sub("", raw)) or ""
    stem, dot, ending = name.rpartition(".")
    if dot and len(name) > LONGEST_NAME:
        name = f"{stem[: LONGEST_NAME - len(ending) - 1]}.{ending}"
    return name[:LONGEST_NAME] or None


def runs_by_name(name):
    # Windows leaves out dots and spaces at the end.
    return name.rstrip(". ").rpartition(".")[2].lower() in RUNS


def runs_by_content(content):
    """By its first bytes. Text that only mentions such a tag further down is no page."""
    head = content[:_HEAD]
    if head.startswith(_PROGRAM):
        return True
    text = head.decode("utf-16" if head[:2] in (b"\xff\xfe", b"\xfe\xff") else "latin-1", "ignore")
    text = text.removeprefix("\xef\xbb\xbf").lstrip("\ufeff\0 \t\r\n\f")
    return text.startswith("<") and bool(_PAGE.search(text))


def of(request):
    return FileAsset.objects.filter(issue=request.pk, is_deleted=False).order_by("created_at", "id")


def all_of(request):
    """Also those that were never sent completely, and those that Plane has marked as deleted."""
    return FileAsset.all_objects.filter(issue=request.pk)


def on_request():
    """Those that stand on the request itself."""
    return Q(entity_type=ATTACHMENT, entity_identifier=None, is_uploaded=True)


def answers(request):
    """Those that are the answer to a question now."""
    return Q(id__in=[file_id for file_id, _ in values.files_held(issues=[request.pk])])


def with_comments(comments):
    rows = FileAsset.objects.filter(comment__in=comments, is_deleted=False)
    return rows.filter(in_comments(comments)).order_by("created_at", "id")


def in_comments(comments):
    return Q(entity_type=IN_COMMENT, comment__in=comments, is_uploaded=True)


def _unused(request):
    return Q(entity_type__in=(ATTACHMENT, IN_COMMENT), comment=None) & ~on_request() & ~answers(request)


def waiting(request, user_id):
    """What this person has sent and not used yet."""
    return Q(created_by=user_id) & _unused(request)


def unused(request, before):
    """What anybody has sent before then and never used, also what Plane has marked as deleted since."""
    return all_of(request).filter(_unused(request), created_at__lt=before)


def with_unused(before):
    """The IDs of the items that have some."""
    rows = FileAsset.all_objects.filter(comment=None, created_at__lt=before, entity_type__in=(ATTACHMENT, IN_COMMENT))
    found = dict(rows.exclude(on_request()).values_list("id", "issue"))
    held = {file_id for file_id, _ in values.files_held(files=list(found))}
    return {issue_id for file_id, issue_id in found.items() if file_id not in held}


def create(request, actor, name, size, *, field_id=None, in_comment=False):
    item = request.issue
    file = FileAsset(
        attributes={"name": name, "type": MIME, "size": size},
        asset=_key(item.workspace_id),
        size=size,
        workspace_id=item.workspace_id,
        project_id=item.project_id,
        issue_id=item.pk,
        entity_type=IN_COMMENT if in_comment else ATTACHMENT,
        entity_identifier=field_id,
    )
    file.save(created_by_id=actor.id)
    # Whatever becomes of it, nothing that is sent to this address stays there.
    later = timezone.now() + SENDING + timedelta(minutes=5)
    jobs.enqueue("req.delete_files", {"names": [file.asset.name]}, private=True, run_at=later)
    return file


def _key(workspace_id):
    """Where it is in the storage. Its name is not part of that, because others would read it there."""
    return f"{workspace_id}/{uuid.uuid4().hex}"


def upload_address(file, http):
    """Where and with which fields the browser posts it. The storage takes no more bytes than were announced."""
    seconds = int(SENDING.total_seconds())
    return S3Storage(request=http).generate_presigned_post(file.asset.name, MIME, int(file.size), seconds)


def take_away(file):
    """Move what arrived to where nobody can send anything. False if nothing arrived."""
    storage = S3Storage()
    bucket = storage.aws_storage_bucket_name
    before, after = file.asset.name, _key(file.workspace_id)
    try:
        storage.s3_client.copy_object(Bucket=bucket, CopySource={"Bucket": bucket, "Key": before}, Key=after)
    except ClientError:
        return False
    file.asset = after
    file.save(update_fields=["asset", "updated_at"])
    jobs.enqueue("req.delete_files", {"names": [before]}, private=True)
    return True


def look(file):
    """`(size, head)` of what arrived in the storage, or None."""
    storage = S3Storage()
    try:
        found = storage.s3_client.get_object(
            Bucket=storage.aws_storage_bucket_name, Key=file.asset.name, Range=f"bytes=0-{_HEAD - 1}"
        )
    except ClientError:
        return None
    return int(found["ContentRange"].rpartition("/")[2]), found["Body"].read()


def arrived(file, size):
    """It was looked at. One for a comment waits for that comment, so that Plane removes it if none is sent."""
    file.size, file.attributes = size, {**file.attributes, "size": size}
    file.storage_metadata = {"ContentLength": size}
    file.is_uploaded = file.entity_type == ATTACHMENT
    file.save()


def put_in(comment, rows):
    rows.update(comment=comment, is_uploaded=True)


def read(file):
    """What is in it, or None."""
    storage = S3Storage()
    try:
        return storage.s3_client.get_object(Bucket=storage.aws_storage_bucket_name, Key=file.asset.name)["Body"].read()
    except ClientError:
        return None


def shown(file):
    return {"id": file.id, "name": file.attributes.get("name"), "size": int(file.size)}


def delete(rows):
    """For good, in the storage too once this change is saved."""
    if names := list(rows.values_list("asset", flat=True)):
        FileAsset.all_objects.filter(id__in=list(rows.values_list("id", flat=True))).delete()
        jobs.enqueue("req.delete_files", {"names": names}, private=True)


def delete_unused_answers(request):
    """A file that was taken out of an answer again."""
    rows = of(request).filter(entity_type=ATTACHMENT, entity_identifier__isnull=False, is_uploaded=True)
    delete(rows.exclude(answers(request)))


@jobs.handler("req.delete_files")
def _delete_in_storage(payload):
    if not S3Storage().delete_files(payload["names"]):
        raise RuntimeError("The storage did not delete the files")
