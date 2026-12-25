#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Check that every file of one place is in the other, by name and size. mc can leave a file out without an error.

check_files.py [--before 2026-12-17_020000] [--checksums 10] <original> <copy>

Both places are written as rclone writes them. Files the original received after --before are left out. --checksums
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
    command = ["rclone", "lsjson", "--recursive", "--files-only", "--no-mimetype", place]
    listing = subprocess.run(command, capture_output=True)
    # 3 means that there is no such folder: nobody has uploaded a file yet.
    if listing.returncode not in (0, 3):
        sys.stderr.buffer.write(listing.stderr)
        sys.exit("the files could not be listed")
    files = [] if listing.returncode else json.loads(listing.stdout)
    return {
        file["Path"]: file["Size"]
        for file in files
        if datetime.fromisoformat(file["ModTime"]).astimezone(timezone.utc).replace(tzinfo=None) < before
    }


def checksum(place, name):
    with subprocess.Popen(["rclone", "cat", f"{place}/{name}"], stdout=subprocess.PIPE) as file:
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
