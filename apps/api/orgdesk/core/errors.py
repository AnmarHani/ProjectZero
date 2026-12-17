# SPDX-License-Identifier: AGPL-3.0-only

from django.http import JsonResponse

from orgdesk.core import i18n


class OdError(Exception):
    """A refusal the screen can explain.

    The text is `errors.<code>` unless the feature keeps it in its own catalogue and passes `message_key`.
    `details` goes to the browser and fills the placeholders of the text.
    """

    def __init__(self, code, status, details=None, *, message_key=None):
        super().__init__(code)
        self.code = code
        self.status = status
        self.details = details or {}
        self.message_key = message_key or f"errors.{code}"


class NotFound(OdError):
    """Takes no arguments: an item that is closed to the caller must look exactly like one that does not exist."""

    def __init__(self):
        super().__init__("not_found", 404)


class Refused(OdError):
    def __init__(self, code="forbidden", details=None, *, message_key=None):
        super().__init__(code, 403, details, message_key=message_key)


class Conflict(OdError):
    def __init__(self, code="conflict", details=None, *, message_key=None):
        super().__init__(code, 409, details, message_key=message_key)


class Invalid(OdError):
    def __init__(self, code="invalid", details=None, *, message_key=None):
        super().__init__(code, 422, details, message_key=message_key)


def error_response(error, request):
    locale = i18n.locale_of(getattr(request, "user", None))
    message = i18n.t(error.message_key, locale, **error.details)
    return JsonResponse({"code": error.code, "message": message, "details": error.details}, status=error.status)


def not_found_response(request):
    return error_response(NotFound(), request)
