#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Collect the texts that Plane writes straight into its code and shows in a pop-up message.

    python3 scripts/orgdesk/collect_literals.py           add new texts to apps/web/orgdesk/i18n/literals/en.json
    python3 scripts/orgdesk/collect_literals.py --check   exit with 1 when a text is missing there or has no Arabic

Three sources: the pop-ups and the calls of `literal` in the web code, the errors of Plane's API, which pages pass on to
a pop-up, and a few constants that are translated where they are shown. The key is the English text. A value inside a text becomes {1}, {2}
and so on.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LITERALS = ROOT / "apps/web/orgdesk/i18n/literals"
SKIPPED = ("node_modules", "/dist/", "/build/", ".react-router", "/orgdesk/", ".test.", ".stories.", "/blocks/src/toast/")

CALL = re.compile(r"\b(?:setToast|updateToast|setPromiseToast|literal|translateLiteral)\(")
RETURNED = re.compile(r"^\s*return (\"(?:[^\"\\]|\\.)*\");$", re.M)
TRANSLATED = re.compile(r"\b[a-zA-Z]*[tT]\((?:[^()]|\([^()]*\))*\)")
COMPARED = re.compile(r"[=!]==?\s*(?:\"[^\"]*\"|'[^']*')")
QUOTED = re.compile(r"\"((?:[^\"\\]|\\.)*)\"")
TEMPLATE = re.compile(r"`([^`]*)`")
CHOICE = re.compile(r"\$\{[^{}?]*\?\s*\"([^\"]*)\"\s*:\s*\"([^\"]*)\"\s*\}")
VALUE = re.compile(r"\$\{[^{}]*\}")

# Texts that Plane builds from pieces in other files.
BUILT = {"private", "public", "Page deleted by {1}", "administrator", "Urgent", "High", "Medium", "Low"}

# The headings of the emoji picker. They come with its data, which exists in no Arabic.
BUILT |= {
    "Smileys & emotion",
    "People & body",
    "Animals & nature",
    "Food & drink",
    "Travel & places",
    "Activities",
    "Objects",
    "Symbols",
    "Flags",
}

# Constants that a page passes to `translateLiteral` or `literal`: the file, and the properties that hold the text.
CONSTANTS = {
    "apps/web/helpers/authentication.helper.tsx": "title|message",
    "packages/utils/src/auth.ts": "label",
    "packages/blocks/src/auth/password/helper.tsx": "message",
    "packages/constants/src/filter.ts": "name",
    "packages/constants/src/state.ts": "label",
    "packages/constants/src/profile.ts": "label",
}

# What is wrong with a name that somebody typed.
MESSAGES = "packages/utils/src/validation.ts"

API = re.compile(
    r"\"(?:error|detail)\":\s*(f?)\"([^\"]+)\"|ValidationError\(\s*(f?)\"([^\"]+)\"|"
    r"ValidationError\(\{\s*\w+\s*:\s*(f?)\"([^\"]+)\""
)


def arguments(text, start):
    """The text of a call from its opening to its closing bracket."""
    depth, quote, i = 0, None, start
    while i < len(text):
        char = text[i]
        if quote:
            if char == "\\":
                i += 1
            elif char == quote:
                quote = None
        elif char in "\"'`":
            quote = char
        elif char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
            if not depth:
                return text[start : i + 1]
        i += 1
    return text[start:]


def numbered(text, value):
    """`"a ${x} b ${y}"` as `"a {1} b {2}"`"""
    count = 0

    def number(_):
        nonlocal count
        count += 1
        return f"{{{count}}}"

    return value.sub(number, text).strip()


def in_call(call):
    call = COMPARED.sub("", TRANSLATED.sub("", call))
    for template in TEMPLATE.findall(call):
        choice = CHOICE.search(template)
        for text in [CHOICE.sub(word, template, count=1) for word in choice.groups()] if choice else [template]:
            yield numbered(text, VALUE)
    for text in QUOTED.findall(TEMPLATE.sub("", call)):
        yield text.replace('\\"', '"')


def is_text(text):
    """Names of types and links are not for people."""
    return bool(re.search(r"[A-Z]", text[:1]) or " " in text) and bool(re.search(r"[a-z]{2}", re.sub(r"\{\d\}", "", text)))


def in_constants(text, names):
    for template, quoted in re.findall(rf"^\s*(?:{names}): (?:\(.*\) => )?(?:`(.+)`|\"(.+)\"),$", text, re.M):
        yield numbered(template, VALUE) or quoted


def collect(root=ROOT):
    found = set(BUILT)
    for path, names in CONSTANTS.items():
        found.update(in_constants((root / path).read_text(encoding="utf-8"), names))
    found.update(json.loads(text) for text in RETURNED.findall((root / MESSAGES).read_text(encoding="utf-8")))
    for base in ("apps/web", "packages"):
        for path in sorted((root / base).rglob("*.ts*")):
            if path.suffix in (".ts", ".tsx") and not any(part in path.as_posix() for part in SKIPPED):
                text = path.read_text(encoding="utf-8")
                for call in CALL.finditer(text):
                    found.update(filter(is_text, in_call(arguments(text, call.end() - 1))))
    for base in ("app", "utils/permissions"):
        for path in sorted((root / "apps/api/plane" / base).rglob("*.py")):
            for match in API.findall(path.read_text(encoding="utf-8")):
                formatted, text = next(pair for pair in zip(match[::2], match[1::2], strict=True) if pair[1])
                found.add(numbered(text, re.compile(r"\{[^{}]*\}")) if formatted else text)
    return found


def read(language):
    path = LITERALS / f"{language}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def problems(found, english, arabic):
    return [f"not in literals/en.json: {text}" for text in sorted(found - english.keys())] + [
        f"no Arabic in literals/ar.json: {text}" for text in sorted(found & english.keys() - arabic.keys())
    ]


if __name__ == "__main__":
    texts = collect()
    if "--check" in sys.argv:
        wrong = problems(texts, read("en"), read("ar"))
        print("\n".join(wrong) or f"All {len(texts)} texts have an Arabic one.")
        sys.exit(1 if wrong else 0)
    LITERALS.mkdir(parents=True, exist_ok=True)
    (LITERALS / "en.json").write_text(
        json.dumps({text: text for text in sorted(texts)}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"{len(texts)} texts")
