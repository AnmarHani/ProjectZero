#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Check that nothing in the product advertises Plane or links to another site without a reason.

    python3 scripts/projectzero/check_promotions.py [repository folder]

Prints one line per problem, starting with the file, and then exits with 1. To accept an address or a word, add it to
scripts/projectzero/outside-links.json with a reason and the number of times it occurs, so that one more in the same file is noticed.
"any" accepts every number. The words and the components that must stay unused are in promotions_rules.json.
"""

import json
import os
import re
import subprocess
import sys
from collections import Counter
from fnmatch import fnmatchcase
from hashlib import sha256
from pathlib import Path

SKIPPED = {"node_modules", "dist", "build", "tests", "__tests__", "stories"}
PAGES = {".html", ".js", ".md"}
SOURCES = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".html", ".css", ".json", ".webmanifest")
TESTS = re.compile(r"\.(test|spec|stories)\.\w+$")
# Made from texts that are checked themselves, and not there in a fresh copy of the repository.
GENERATED = re.compile(r"\.generated\.\w+$")
ADDRESS = re.compile(r"(?:https?://|mailto:[\w.+-]*@)([\w-]+(?:\.[\w-]+)+)")
LOCALES = "packages/i18n/src/locales/"
FORMER_NAME = "5700f551a22e5d897741929c4fd294901e14897bfa02c79142c802065cc3c4f8"
EMAILS = "apps/api/projectzero/templates/emails/"
PLANE_EMAILS = "apps/api/templates/emails/"


def pages(root):
    """What people read about the product outside of it."""
    for top in ("docs", "deployments/projectzero"):
        yield from (each.relative_to(root).as_posix() for each in (root / top).rglob("*") if each.suffix in PAGES)
    yield from (each.name for each in root.glob("*.md"))


def sources(root):
    yield from pages(root)
    for top in ("apps/web", "apps/admin", "packages", EMAILS):
        for folder, names, files in os.walk(root / top):
            names[:] = [name for name in names if name not in SKIPPED and not name.startswith(".")]
            for name in files:
                file = Path(folder, name).relative_to(root).as_posix()
                if not name.endswith(SOURCES) or name in ("package.json", "tsconfig.json"):
                    continue
                if TESTS.search(name) or GENERATED.search(name):
                    continue
                if file.startswith(LOCALES) and not file.startswith((LOCALES + "en/", LOCALES + "ar/")):
                    continue
                yield file


def findings(root, rules):
    """(file, line, match) for every address on another site and every promotion word."""
    words = re.compile("|".join(f"(?:{word})" for word in rules["words"]))
    for file in sources(root):
        for number, line in enumerate((root / file).read_text(encoding="utf-8").splitlines(), 1):
            for match in ADDRESS.finditer(line):
                yield file, number, match[1].lower()
            for match in words.finditer(line):
                yield file, number, match[0].lower()


def mounted(root, rules):
    """(file, line, name) for every use of a component that must stay unused."""
    names = {name: allowed for rule in rules["not_mounted"] for name, allowed in [(rule["name"], rule["allowed"])]}
    pattern = re.compile("|".join(rf"(?<![\w-]){re.escape(name)}(?![\w-])" for name in names))
    for file in sources(root):
        if file.endswith((".ts", ".tsx")):
            for number, line in enumerate((root / file).read_text(encoding="utf-8").splitlines(), 1):
                for match in pattern.finditer(line):
                    if not any(fnmatchcase(file, allowed) for allowed in names[match[0]]):
                        yield file, number, match[0]


def check(root):
    root = Path(root)
    rules = json.loads(Path(__file__).with_name("promotions_rules.json").read_text(encoding="utf-8"))
    allowed = json.loads((root / "scripts/projectzero/outside-links.json").read_text(encoding="utf-8"))
    seen, problems = Counter(), []
    for file, line, match in findings(root, rules):
        entry = next(
            (i for i, rule in enumerate(allowed) if match in rule["match"] and fnmatchcase(file, rule["file"])), None
        )
        if entry is None:
            problems.append(f"{file}:{line}: '{match}' is not in scripts/projectzero/outside-links.json")
        seen[entry, match] += 1
    for file, line, name in mounted(root, rules):
        problems.append(f"{file}:{line}: uses {name}, which promotions_rules.json keeps out of the product")
    for i, rule in enumerate(allowed):
        if not rule["reason"].strip():
            problems.append(f"scripts/projectzero/outside-links.json: {rule['file']} has no reason")
        for match, count in rule["match"].items():
            if seen[i, match] != count and (count != "any" or not seen[i, match]):
                problems.append(f"{rule['file']}: '{match}' is there {seen[i, match]} times, {count} accepted")
    never_sent = re.findall(r"^- `([^`]+)`", (root / EMAILS / "NEVER_SENT.md").read_text(encoding="utf-8"), re.M)
    for path in sorted((root / PLANE_EMAILS).rglob("*.html")):
        name = path.relative_to(root / PLANE_EMAILS).as_posix()
        if name not in never_sent and not (root / EMAILS / name).exists():
            problems.append(f"{PLANE_EMAILS}{name}: has no replacement in {EMAILS} and is not in NEVER_SENT.md")
    return problems


def former_name(root):
    """Files that say what this product was called before, in their text or in their path. The name stands here only as
    its digest, because else this file would be the first one found."""
    git = ["git", "-C", str(root), "ls-files", "-z"]
    names = subprocess.run(git, check=True, capture_output=True, text=True).stdout.split("\0")
    known = {}
    for name in filter(None, names):
        path = Path(root, name)
        text = path.read_bytes() if path.is_file() and not path.is_symlink() else b""
        # A picture holds any letters by chance.
        text = b"" if b"\0" in text else text
        for word in {word for word in re.findall(rb"[a-z]{7,}", text.lower() + b"\n" + name.lower().encode())}:
            if word not in known:
                parts = {word[at : at + 7] for at in range(len(word) - 6)}
                known[word] = any(sha256(part).hexdigest() == FORMER_NAME for part in parts)
            if known[word]:
                yield f"{name}: has the former name of this product"


if __name__ == "__main__":
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
    found = [*check(root), *former_name(root)]
    print("\n".join(found) or "No promotions and no unexplained links.")
    sys.exit(1 if found else 0)
