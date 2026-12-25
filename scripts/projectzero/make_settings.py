#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Make docs/self-hosting/configuration.md from the catalogue of all settings of a server.

    python3 scripts/projectzero/make_settings.py           writes the page
    python3 scripts/projectzero/make_settings.py --check   changes nothing, exits with 1 if something does not fit

The catalogue is deployments/projectzero/settings.json. A setting has a name, the files it can stand in, a default, and
what it means. "page" names the page in the app that has it as well. "not_for_you" names the variables that nobody has
to set, with the reason. The check also looks for variables in the Docker Compose files, the examples and the code that
are in neither, and for settings that nothing reads.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SERVER = ROOT / "deployments/projectzero"
PAGE = ROOT / "docs/self-hosting/configuration.md"
MAIN, API, LIVE = ".env", "apps/api/.env", "apps/live/.env"
EXAMPLES = {
    ".env.example": MAIN,
    "deployments/projectzero/.env.example": MAIN,
    "apps/api/.env.example": API,
    "apps/live/.env.example": LIVE,
}
NAME = r"([A-Z][A-Z0-9_]+)"
# os.environ.get("X"), os.environ["X"], os.getenv("X"), and the functions of the settings that read a variable.
READ_BY_API = re.compile(rf"""(?:environ(?:\.get\(|\[)|getenv\(|_retention_days\()\s*["']{NAME}["']""")
READ_BY_LIVE = re.compile(rf"^  {NAME}: z\b", re.M)
IN_COMPOSE = re.compile(rf"\$\{{{NAME}(?::-([^${{}}]*)\}})?")
READ_BY_COMMAND = re.compile(rf"value_of (\S+) {NAME}")
# Docker Compose reads these by itself.
OF_COMPOSE = {"COMPOSE_FILE", "COMPOSE_PROFILES", "COMPOSE_PROJECT_NAME"}


def python_files():
    for path in sorted((ROOT / "apps/api").rglob("*.py")):
        if not {"tests", "venv", ".venv", "node_modules"} & set(path.relative_to(ROOT).parts):
            yield path


def used():
    """{file: {name: where it is read}} and {name: default in the Docker Compose files}"""
    found, defaults = {MAIN: {name: "Docker Compose" for name in OF_COMPOSE}, API: {}, LIVE: {}}, {}

    def note(file, name, path):
        found[file].setdefault(name, path.relative_to(ROOT).as_posix())

    for path in [ROOT / "docker-compose.yml", SERVER / "docker-compose.yml", *sorted((SERVER / "https").glob("*.yml"))]:
        for name, default in IN_COMPOSE.findall(path.read_text(encoding="utf-8")):
            note(MAIN, name, path)
            if default:
                defaults[name] = default
    for path in [SERVER / "projectzero", *sorted((SERVER / "lib").glob("*.sh"))]:
        for file, name in READ_BY_COMMAND.findall(path.read_text(encoding="utf-8")):
            if file in found:
                note(file, name, path)
    for path in python_files():
        for name in READ_BY_API.findall(path.read_text(encoding="utf-8")):
            note(API, name, path)
    path = ROOT / "apps/live/src/env.ts"
    for name in READ_BY_LIVE.findall(path.read_text(encoding="utf-8")):
        note(LIVE, name, path)
    return found, defaults


def examples():
    for example, file in EXAMPLES.items():
        for name in re.findall(rf"^{NAME}=", (ROOT / example).read_text(encoding="utf-8"), re.M):
            yield example, file, name


def problems(catalogue):
    settings, others = catalogue["settings"], catalogue["not_for_you"]
    places = {setting["name"]: setting["files"] for setting in settings}
    found, defaults = used()
    if len(places) != len(settings):
        yield "a setting is there twice"
    for name in sorted(set(places) & set(others)):
        yield f'{name}: is a setting and in "not_for_you"'
    for setting in settings:
        name = setting["name"]
        if setting["group"] not in catalogue["groups"] or not setting["meaning"].strip():
            yield f"{name}: needs a group and a meaning"
        for file in setting["files"]:
            if name not in found[file]:
                yield f"{name}: nothing reads it from {file}"
        if MAIN in setting["files"] and defaults.get(name, setting["default"]) != setting["default"]:
            yield f"{name}: the default is {defaults[name]} in the Docker Compose files"
    for file, names in found.items():
        for name, where in sorted(names.items()):
            # Docker Compose hands on to the API what stands in .env, so there one place is enough.
            if name not in others and (name not in places or file == MAIN and MAIN not in places[name]):
                yield f"{name}: {where} reads it from {file}, but the catalogue does not say so"
    for example, _, name in examples():
        if name not in others and name not in places:
            yield f"{name}: is in {example}, but not in the catalogue"
    known = {name for names in found.values() for name in names} | {name for *_, name in examples()}
    for name in sorted(set(others) - known):
        yield f"{name}: nothing reads it any more"


def table(head, rows):
    """As the formatter of the repository writes it."""
    rows = [head, *rows]
    widths = [max(len(row[column]) for row in rows) for column in range(len(head))]
    lines = [f"| {' | '.join(cell.ljust(width) for cell, width in zip(row, widths))} |" for row in rows]
    return "\n".join([lines[0], f"| {' | '.join('-' * width for width in widths)} |", *lines[1:]])


def page(catalogue):
    said = [
        "<!-- Made by scripts/projectzero/make_settings.py from deployments/projectzero/settings.json. -->",
        "# All settings of a server",
        "The settings are in three files in the folder of the server. `projectzero install` and `prepare.sh` write them, and "
        "most servers never need another change.",
        "- `.env`: Docker, the proxy, backups, updates, and most of what is special to ProjectZero\n"
        "- `apps/api/.env`: the API and the background jobs\n"
        "- `apps/live/.env`: the realtime server",
        "After a change, check the files and apply them, in the folder of the server:",
        "```sh\n./projectzero config check\ndocker compose up -d\n```",
        "A value with a space goes between double quotes. The app does not start while a required setting is empty.",
    ]
    for key, title in catalogue["groups"].items():
        said.append(f"## {title}")
        if key in catalogue["notes"]:
            said.append(catalogue["notes"][key])
        settings = [setting for setting in catalogue["settings"] if setting["group"] == key]
        has_page = any("page" in setting for setting in settings)
        rows = []
        for setting in settings:
            default = (
                "Required" if setting["required"] else f"`{setting['default']}`" if setting["default"] else "Empty"
            )
            row = [f"`{setting['name']}`", ", ".join(f"`{file}`" for file in setting["files"]), default]
            rows.append([*row, *([setting.get("page", "")] if has_page else []), setting["meaning"]])
        said.append(table(["Setting", "File", "If not set", *(["Page"] if has_page else []), "Meaning"], rows))
    said.append("## Leave these as they are")
    said.append("The app or the Docker Compose files read them too, but there is no reason to change them on a server.")
    said.append(
        table(["Variable", "Why"], [[f"`{name}`", why] for name, why in sorted(catalogue["not_for_you"].items())])
    )
    return "\n\n".join(said) + "\n"


if __name__ == "__main__":
    catalogue = json.loads((SERVER / "settings.json").read_text(encoding="utf-8"))
    wrong = list(problems(catalogue))
    if sys.argv[1:] == ["--check"]:
        if not PAGE.exists() or PAGE.read_text(encoding="utf-8") != page(catalogue):
            wrong.append(f"{PAGE.relative_to(ROOT)} is behind. Run: python3 scripts/projectzero/make_settings.py")
    elif sys.argv[1:]:
        sys.exit(__doc__)
    else:
        PAGE.write_text(page(catalogue), encoding="utf-8")
    print("\n".join(wrong) or "Every setting is explained.")
    sys.exit(1 if wrong else 0)
