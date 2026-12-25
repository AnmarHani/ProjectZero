# SPDX-License-Identifier: AGPL-3.0-only

"""Files on a request. Whoever may open the request opens the files of its answers and those on the request itself. A
file in a comment is for the readers of that comment, so one in a private note is for those of private notes. A file
that somebody has only just sent is theirs alone, as is every file of a draft."""

from django.utils import timezone

from projectzero.core.errors import Conflict, Invalid, NotFound, Refused
from projectzero.req import types, visibility
from projectzero.req.content import files
from projectzero.req.service import comments
from projectzero.req.service.base import locked
from projectzero.req.service.drafts import is_editable, is_sent_back


def readable(user_id, request):
    """Those that the person may open, the oldest first."""
    found = files.on_request() | files.answers(request) | files.in_comments(comments.list(user_id, request))
    return files.of(request).filter(found | files.waiting(request, user_id))


def on_request(user_id, request):
    return readable(user_id, request).filter(files.on_request()).select_related("created_by")


def begin(user, request_id, name, size, field_id=None, comment=False):
    """The row of a file that is about to be sent: the answer to the question `field_id`, for a comment, or for the
    request itself."""
    with locked(request_id, user.id) as request:
        if field_id:
            if not (is_editable(request, user.id) or is_sent_back(request, user.id)):
                raise Conflict("not_editable", message_key="requests.not_editable")
            version = request.type_version or request.type.current_version
            asked = {one["field_id"]: one["type"] for one in types.questions_of(version.definition)}
            if asked.get(field_id) not in ("file", "files"):
                raise Invalid("unsupported_type", message_key="fields.errors.unsupported_type")
        elif request.submitted_at is None:
            raise Conflict("not_sent", message_key="request_files.not_sent")
        elif not comments.may_comment(request, visibility.lines(user.id, request)):
            raise Refused()
        name = files.clean_name(name)
        if not name or files.runs_by_name(name):
            raise _refused("not_taken")
        if size > files.limit():
            raise _refused("too_big", size=files.limit() // (1024 * 1024))
        started = timezone.now() - files.SENDING
        files.delete(files.of(request).filter(files.waiting(request, user.id), created_at__lt=started))
        # Of the others only those the person knows of: "20 is the most" may not tell that there are private notes.
        if readable(user.id, request).count() >= files.MOST_FILES:
            raise _refused("too_many", most=files.MOST_FILES)
        return files.create(request, user, name, size, field_id=field_id, in_comment=comment)


def finish(user, request_id, file_id):
    """The browser has sent it. Look at what really arrived, once nobody can exchange it any more."""
    with locked(request_id, user.id) as request:
        row = readable(user.id, request).filter(created_by=user.id, pk=file_id)
        file = row.first()
        if file is None:
            raise NotFound()
        if file.storage_metadata:  # It was looked at before, and the browser asks again.
            return file
        size, head = (files.take_away(file) and files.look(file)) or (0, b"")
        code = "not_arrived" if not size else "not_taken" if files.runs_by_content(head) else None
        if code:
            files.delete(row)
        else:
            files.arrived(file, size)
    if code:  # Only now, so that it stays deleted.
        raise _refused(code)
    return file


def open(user_id, request, file_id):
    """`(file, content)` for the download. The content is looked at again: what counts as a page or a program may have
    grown since it was sent."""
    file = readable(user_id, request).filter(pk=file_id, storage_metadata__has_key="ContentLength").first()
    content = file and files.read(file)
    if not content or files.runs_by_content(content):
        raise NotFound()
    return file, content


def remove(user, request_id, file_id):
    """One's own, for as long as a comment can be changed. The file of an answer goes with the answer, and that of a
    comment with the comment."""
    with locked(request_id, user.id) as request:
        row = readable(user.id, request).filter(pk=file_id)
        file = row.first()
        if file is None:
            raise NotFound()
        if file.created_by_id != user.id or not row.filter(files.on_request() | files.waiting(request, user.id)):
            raise Refused()
        if not comments.is_fresh(file):
            raise Conflict("too_late", message_key="request_files.too_late")
        files.delete(row)


def _refused(code, **details):
    return Invalid(code, details, message_key=f"request_files.{code}")
