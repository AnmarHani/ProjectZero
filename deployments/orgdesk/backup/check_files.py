#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Check that every file of one place is in the other, by name and size. mc can leave a file out without an error.

check_files.py [--before 2026-12-17_020000] [--checksums 10] <original> <copy>

Both places are written as mc writes them. Files the original received after --before are left out. --checksums
also compares the content of that many files, picked at random. Prints one line, without file names: they can say
something about a private request.
"""

import argparse
import hashlib
import json
import random
import subprocess
import sys
from datetime import datetime, timezone

parser = argparse.ArgumentParser()
parser.add_argument("--before", type=lambda text: datetime.strptime(text, "%Y-%m-%d_%H%M%S"), default=datetime.max)
parser.add_argument("--checksums", type=int, default=0)
parser.add_argument("original")
parser.add_argument("copy")
args = parser.parse_args()


def sizes(place, before=datetime.max):
    listing = subprocess.run(["mc", "ls", "--recursive", "--json", place], stdout=subprocess.PIPE)
    if listing.returncode:
        sys.exit("the files could not be listed")
    files = [json.loads(line) for line in listing.stdout.splitlines()]
    return {
        file["key"]: file["size"]
        for file in files
        if datetime.fromisoformat(file["lastModified"]).astimezone(timezone.utc).replace(tzinfo=None) < before
    }


def checksum(place, name):
    with subprocess.Popen(["mc", "cat", f"{place}/{name}"], stdout=subprocess.PIPE) as file:
        return hashlib.file_digest(file.stdout, "sha256").digest()


original = sizes(args.original, args.before)
copy = sizes(args.copy)
present = [name for name, size in original.items() if copy.get(name) == size]
missing = len(original) - len(present)
sample = random.sample(present, min(args.checksums, len(present)))
different = sum(checksum(args.original, name) != checksum(args.copy, name) for name in sample)
if missing or different:
    sys.exit(
        f"{missing} of {len(original)} files are missing or have another size, "
        f"{different} of {len(sample)} checksums differ"
    )
print(f"{len(sample)} files" if args.checksums else f"{len(original)} files")
