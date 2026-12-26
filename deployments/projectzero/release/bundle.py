#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Make the files of a release: what a server needs besides the images.

    python3 deployments/projectzero/release/bundle.py <images> <folder> [--version 1.2.3] [--date 2026-12-31]

<images> has a line for each image: its name and its checksum, such as "api sha256:...". Into <folder> go
projectzero-1.2.3.tar.gz, release.json and SHA256SUMS. The version is the one in the file VERSION if none is named.

The archive holds this folder without what only a copy of the source code needs. Its Docker Compose files are the same
ones, with images from the registry in place of folders to build. stops.json beside this file says from which version a
server can go to this one directly, and what the owner must read before a new major version.
"""

import argparse
import gzip
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[1]
REGISTRY = "ghcr.io/anmarhani"
PAGE = "https://github.com/AnmarHani/ProjectZero/releases/tag/v"
IMAGES = ("api", "web", "admin", "live", "proxy", "backup", "updater")
FILES = (
    "projectzero",
    "prepare.sh",
    "settings.json",
    ".env.example",
    "backup/restore.sh",
    *(path.relative_to(HERE).as_posix() for path in sorted((HERE / "lib").iterdir()) if path.is_file()),
)
EXAMPLES = (".env.example", "apps/api/.env.example", "apps/live/.env.example")
# Which services run from which of our images. The others come from their makers.
SERVICES = {
    **dict.fromkeys(("api", "worker", "beat-worker", "migrator"), "api"),
    **{name: name for name in IMAGES if name != "api"},
}


def compose(text, version, base):
    """A Compose file of the source code as a server without it needs it. `base` leads from there to Plane's file."""
    text = re.sub(r"^x-version: &version .*$", f"x-version: &version {version}", text, flags=re.M)
    # Nothing is built there.
    text = re.sub(r"^    build:(?: .+\n|\n(?:      .*\n)+)", "", text, flags=re.M)
    text = re.sub(r"^  # backup/test\.sh .*\n  image: \$\{PZ_IMAGE_API:.*\n", "", text, flags=re.M)
    text = re.sub(r"^    image: \$\{PZ_IMAGE_BACKUP:.*\n", "", text, flags=re.M)
    text = re.sub(r"(file: )(?:\.\./)+docker-compose\.yml", rf"\g<1>{base}plane.yml", text)
    return text.replace("/apps/proxy/Caddyfile.projectzero:", "/releases/" + version + "/Caddyfile:")


def with_images(text, version):
    def add(match):
        image = SERVICES.get(match[1])
        line = f"    image: ${{PZ_IMAGES:-{REGISTRY}}}/projectzero-{image}:{version}\n" if image else ""
        return match[0] + line

    head, services = text.split("\nservices:\n", 1)
    return head + "\nservices:\n" + re.sub(r"^  ([a-z-]+):\n", add, services, flags=re.M)


def contents(version, release):
    """{path in the archive: (content, may it be run)}"""
    files = {}
    for name in FILES:
        files[name] = ((HERE / name).read_bytes(), os.access(HERE / name, os.X_OK))
    for name in EXAMPLES:
        files[f"examples/{name}"] = ((ROOT / name).read_bytes(), False)
    plane = compose((ROOT / "docker-compose.yml").read_text(), version, "")
    made = {
        "Caddyfile": (ROOT / "apps/proxy/Caddyfile.projectzero").read_text(),
        "docker-compose.yml": with_images(compose((HERE / "docker-compose.yml").read_text(), version, ""), version),
        # Docker Compose before 5.3 looks for these files also where docker-compose.yml takes them back.
        "plane.yml": plane.replace("- ./apps/", "- ../../apps/").replace("- .env\n", "- ../../.env\n"),
        "release.json": release,
        **{
            f"https/{path.name}": compose(path.read_text(), version, "../")
            for path in sorted((HERE / "https").glob("*.yml"))
        },
    }
    for name in ("LICENSE.txt", "CHANGELOG.md"):
        made[name] = (ROOT / name).read_text(encoding="utf-8")
    return files | {name: (text.encode(), False) for name, text in made.items()}


def archive(files, folder, when):
    """The same content gives the same bytes, whoever makes it."""
    packed = io.BytesIO()
    with (
        gzip.GzipFile(fileobj=packed, mode="wb", mtime=0) as zipped,
        tarfile.open(fileobj=zipped, mode="w", format=tarfile.USTAR_FORMAT) as tar,
    ):
        for name in sorted(files):
            content, runs = files[name]
            entry = tarfile.TarInfo(f"{folder}/{name}")
            entry.size, entry.mode, entry.mtime = len(content), 0o755 if runs else 0o644, when
            tar.addfile(entry, io.BytesIO(content))
    return packed.getvalue()


def settled(folder, file, mode):
    """What Docker Compose makes of the files, without what differs on purpose."""
    env = {"PATH": os.environ["PATH"], "HOME": os.environ.get("HOME", "/"), "PZ_TLS": mode, "PZ_HOME": "/srv/pz"}
    command = [
        "docker",
        "compose",
        "--env-file",
        ".env",
        "--profile",
        "updater",
        "-f",
        file,
        "config",
        "--format",
        "json",
    ]
    done = subprocess.run(command, cwd=folder, env=env, capture_output=True, text=True)
    if done.returncode:
        sys.exit(f"Docker Compose does not take {file} with PZ_TLS={mode}: {done.stderr.strip()}")
    told = json.loads(done.stdout)
    told, images = {name: part for name, part in told.items() if not name.startswith("x-")}, {}
    for name, service in told["services"].items():
        images[name] = service.pop("image", None)
        service.pop("build", None)
    text = json.dumps(told, sort_keys=True).replace(str(folder), "")
    return re.sub(r"/(apps/proxy/Caddyfile\.projectzero|releases/[\d.]+/Caddyfile)", "/Caddyfile", text), images


def compare(files, version):
    """The files of the release must start the same services as the source code does."""
    with tempfile.TemporaryDirectory() as place:
        place = Path(place).resolve()
        settings = (HERE / ".env.example").read_text() + (ROOT / ".env.example").read_text()
        settings += "VALKEY_PASSWORD=a\nVALKEY_LIVE_PASSWORD=b\nWEB_URL=https://desk.example.com\n"
        for name, text in ((".env", settings), ("apps/api/.env", "A=1\n"), ("apps/live/.env", "B=2\n")):
            (place / name).parent.mkdir(parents=True, exist_ok=True)
            (place / name).write_text(text)
        for name, (content, _) in files.items():
            (place / "releases" / version / name).parent.mkdir(parents=True, exist_ok=True)
            (place / "releases" / version / name).write_bytes(content)
        for path in [ROOT / "docker-compose.yml", *HERE.glob("*.yml"), *HERE.glob("https/*.yml")]:
            copy = place / path.relative_to(ROOT)
            copy.parent.mkdir(parents=True, exist_ok=True)
            text = path.read_text()
            copy.write_text(re.sub(r"^(x-version: &version ).*$", rf"\g<1>{version}", text, flags=re.M))
        for mode in ("proxy", "auto", "files"):
            source, _ = settled(place, "deployments/projectzero/docker-compose.yml", mode)
            made, images = settled(place, f"releases/{version}/docker-compose.yml", mode)
            if source != made:
                sys.exit(f"With PZ_TLS={mode} the release would start other services than the source code.")
            for name, image in SERVICES.items():
                if images[name] != f"{REGISTRY}/projectzero-{image}:{version}":
                    sys.exit(f"The service {name} has the image {images[name]}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("images", type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--version", default=(ROOT / "VERSION").read_text().strip())
    parser.add_argument("--date", default=datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    given = parser.parse_args()
    if not re.fullmatch(r"\d+\.\d+\.\d+", given.version):
        sys.exit(f'"{given.version}" is not a version such as 1.2.3')
    digests = dict(line.split() for line in given.images.read_text().splitlines() if line.strip())
    if set(digests) != set(IMAGES) or not all(re.fullmatch(r"sha256:[0-9a-f]{64}", each) for each in digests.values()):
        sys.exit(f"{given.images} must have a line with a checksum for each of: {', '.join(IMAGES)}")
    release = {
        "version": given.version,
        "date": given.date,
        "notes_url": PAGE + given.version,
        **json.loads((HERE / "release/stops.json").read_text(encoding="utf-8")),
        "images": {name: f"{REGISTRY}/projectzero-{name}@{digests[name]}" for name in IMAGES},
    }
    release = json.dumps(release, indent=2, ensure_ascii=False) + "\n"
    files = contents(given.version, release)
    compare(files, given.version)
    when = int(datetime.fromisoformat(given.date).replace(tzinfo=timezone.utc).timestamp())
    name = f"projectzero-{given.version}"
    made = {f"{name}.tar.gz": archive(files, name, when), "release.json": release.encode()}
    given.folder.mkdir(parents=True, exist_ok=True)
    for file, content in made.items():
        (given.folder / file).write_bytes(content)
    sums = "".join(f"{hashlib.sha256(content).hexdigest()}  {file}\n" for file, content in made.items())
    (given.folder / "SHA256SUMS").write_text(sums)
    print(sums, end="")


if __name__ == "__main__":
    main()
