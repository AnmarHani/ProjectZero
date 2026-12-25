# SPDX-License-Identifier: AGPL-3.0-only

"""The text of a secret: `pz_`, 256 random bits, and a checksum of six characters.

The mark lets a scanner find one that somebody saved in the wrong place, and the checksum tells one that was typed or
cut wrong without a question to the database.
"""

import base64
import re
import secrets
import zlib
from hashlib import sha256

MARK = "pz_"
FORM = re.compile(rf"{MARK}[A-Za-z0-9_-]{{49}}")


def _checksum(text):
    return base64.urlsafe_b64encode(zlib.crc32(text.encode()).to_bytes(4)).decode().rstrip("=")


def new():
    text = MARK + secrets.token_urlsafe(32)
    return text + _checksum(text)


def is_well_formed(text):
    return bool(FORM.fullmatch(text)) and _checksum(text[:-6]) == text[-6:]


def digest(text):
    return sha256(text.encode()).hexdigest()
