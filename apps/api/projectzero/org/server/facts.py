# SPDX-License-Identifier: AGPL-3.0-only

"""How the server is set up and how it does. Only to read: what is wrong here is put right on the server itself."""

import socket
import ssl
from urllib.parse import urlsplit

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from cryptography import x509
from cryptography.x509.oid import NameOID
from django.conf import settings

from projectzero.core import health
from plane.settings.storage import S3Storage

WAYS = ("proxy", "auto", "files")
SECONDS = 3


def https():
    """`way` says who takes care of HTTPS: "proxy" for something in front of the server, "auto" or "files"."""
    parts = urlsplit(settings.WEB_URL or "")
    is_on = parts.scheme == "https"
    return {
        "way": settings.PZ_TLS if settings.PZ_TLS in WAYS else "proxy",
        "domain": parts.netloc.rpartition("@")[2],
        "is_on": is_on,
        "certificate": _certificate(parts) if is_on and parts.hostname else None,
    }


def _certificate(address):
    """`{issuer, expires_at}` of what this server shows to a browser, whether or not it is any good.

    None when it cannot be read from here, as behind some routers."""
    context = ssl.create_default_context()
    context.check_hostname, context.verify_mode = False, ssl.CERT_NONE
    try:
        with (
            socket.create_connection((address.hostname, address.port or 443), SECONDS) as connection,
            context.wrap_socket(connection, server_hostname=address.hostname) as opened,
        ):
            found = x509.load_der_x509_certificate(opened.getpeercert(binary_form=True))
        names = [found.issuer.get_attributes_for_oid(kind) for kind in (NameOID.ORGANIZATION_NAME, NameOID.COMMON_NAME)]
        issuer = next((str(some[0].value)[:200] for some in names if some), "")
        return {"issuer": issuer, "expires_at": found.not_valid_after_utc.isoformat()}
    except (OSError, ValueError, TypeError):
        return None


def _storage():
    storage = S3Storage()
    client = boto3.client(
        "s3",
        aws_access_key_id=storage.aws_access_key_id,
        aws_secret_access_key=storage.aws_secret_access_key,
        region_name=storage.aws_region,
        endpoint_url=storage.aws_s3_endpoint_url,
        config=Config(
            signature_version="s3v4",
            connect_timeout=health.LIMIT,
            read_timeout=health.LIMIT,
            retries={"total_max_attempts": 1},
        ),
    )
    try:
        client.head_bucket(Bucket=storage.aws_storage_bucket_name)
    except ClientError as error:
        # A key that may read and write files and nothing else gets 403 here, and works.
        if error.response["ResponseMetadata"]["HTTPStatusCode"] != 403:
            raise


def services():
    """Whether each of them answers."""
    checks = {**health.CHECKS, "storage": _storage}
    return {name: health.passes(name, check) for name, check in checks.items()}
