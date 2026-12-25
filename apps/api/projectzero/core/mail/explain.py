# SPDX-License-Identifier: AGPL-3.0-only

import smtplib
import socket
import ssl

from projectzero.core.errors import PzError


def explain(error):
    """Why an email was not sent, as a key of the catalogue `mail`."""
    if isinstance(error, PzError):
        return error.code
    if isinstance(error, smtplib.SMTPAuthenticationError):
        return "login_refused"
    if isinstance(error, smtplib.SMTPNotSupportedError):
        return "login_not_offered" if "AUTH" in str(error) else "tls_not_offered"
    if isinstance(error, smtplib.SMTPSenderRefused):
        return "login_needed" if error.smtp_code == 530 else "sender_refused"
    if isinstance(error, smtplib.SMTPRecipientsRefused):
        return "recipient_refused"
    if isinstance(error, smtplib.SMTPDataError):
        return "message_refused"
    if isinstance(error, smtplib.SMTPException):
        return "not_an_email_server"
    if isinstance(error, ssl.SSLError):
        return "tls_failed"
    if isinstance(error, socket.gaierror):
        return "server_not_found"
    if isinstance(error, TimeoutError):
        return "timeout"
    if isinstance(error, ConnectionRefusedError):
        return "connection_refused"
    if isinstance(error, OSError):
        return "not_reachable"
    return "unknown"


def reply(error):
    """The relay's own words."""
    if isinstance(error, smtplib.SMTPRecipientsRefused):
        answers = error.recipients.values()
    elif isinstance(error, smtplib.SMTPResponseException):
        answers = [(error.smtp_code, error.smtp_error)]
    else:
        return f"{type(error).__name__}: {error}"
    return "; ".join(
        f"{code} {text.decode('utf-8', 'replace') if isinstance(text, bytes) else text}" for code, text in answers
    )
