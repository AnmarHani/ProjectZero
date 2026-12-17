#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Find the texts that components show without asking the catalogue, so that they stay English on an Arabic page.

    python3 scripts/orgdesk/collect_text_nodes.py <files or folders>          list them, with file and line
    python3 scripts/orgdesk/collect_text_nodes.py --check <files or folders>  and exit with 1 when there is one
    python3 scripts/orgdesk/collect_text_nodes.py --count <files or folders>  how many there are in each folder

It reads text between tags, the attributes and properties that hold text, and the two words of a choice such as
`open ? "Close" : "Open"`. A line that no reader sees is silenced with the comment `od-text-ok: <reason>` at its end or
on the line before. Pop-up messages are not listed: `collect_literals.py` takes care of them.
"""

import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Files of Plane's whose English nobody sees. They stay as they are, which keeps merges easy.
NOT_SHOWN = {
    "apps/web/app/(all)/[workspaceSlug]/(settings)/settings/(workspace)/billing/page.tsx": "W19: no route leads there",
    "apps/web/app/(all)/[workspaceSlug]/(settings)/settings/(workspace)/integrations/page.tsx": "no route leads there",
    "apps/web/app/(all)/accounts/forgot-password/layout.tsx": "components/auth-screens/header.tsx sets the translated title",
    "apps/web/app/(all)/accounts/reset-password/layout.tsx": "components/auth-screens/header.tsx sets the translated title",
    "apps/web/app/(all)/accounts/set-password/layout.tsx": "components/auth-screens/header.tsx sets the translated title",
    "apps/web/app/(all)/sign-up/layout.tsx": "components/auth-screens/header.tsx sets the translated title",
    "apps/web/app/error/dev.tsx": "only while developing",
    "apps/web/components/account/terms-and-conditions.tsx": "W19: Plane's terms are not ours to show",
    "apps/web/components/auth-screens/footer.tsx": "W19: Plane's customers",
    "apps/web/components/auth-screens/workspace/not-a-member.tsx": "nothing imports it",
    "apps/web/components/core/modals/gpt-assistant-popover.tsx": "W21: orgdesk/ai stands there",
    "apps/web/components/estimates/estimate-search.tsx": "nothing imports it",
    "apps/web/components/exporter/export-modal.tsx": "nothing imports it",
    "apps/web/components/exporter/single-export.tsx": "nothing imports it",
    "apps/web/components/navigation/app-rail-hoc.tsx": "the app rail is switched off (lib/app-rail/provider.tsx)",
    "apps/web/components/navigation/app-rail-root.tsx": "the same",
    "apps/web/components/pages/editor/ai/ask-pi-menu.tsx": "W21: orgdesk/ai stands there",
    "apps/web/components/pages/editor/ai/menu.tsx": "W21: orgdesk/ai stands there",
    "apps/web/components/project-states/state-delete-modal.tsx": "nothing imports it",
    "apps/web/components/project/integration-card.tsx": "nothing imports it",
    "apps/web/components/project/multi-select-modal.tsx": "nothing imports it",
    "apps/web/components/project/publish-project/modal.tsx": "projects are not published (CAN_PUBLISH_PROJECTS)",
    "apps/web/components/project/send-project-invitation-modal.tsx": "nothing imports it",
    "apps/web/components/project/settings/features-list.tsx": "the list draws its keys, not these titles",
    "apps/web/components/project/settings/member-columns.tsx": "only NameColumn is used, and it has no text",
    "apps/web/components/projects/settings/useProjectColumns.tsx": "each column draws its own heading",
    "apps/web/components/web-hooks/empty-state.tsx": "nothing imports it",
    "apps/web/components/workspace-notifications/sidebar/notification-card/content.tsx": (
        "its words are only the fallback of orgdesk/notices/item-sentence.tsx"
    ),
    "apps/web/components/workspace/settings/invitations-list-item.tsx": "orgdesk/components/people stands there",
    "apps/web/components/workspace/settings/member-columns.tsx": "orgdesk/components/people stands there",
}

NAMES = (
    "title|label|placeholder|alt|aria-label|ariaLabel|description|header|subHeader|heading|subHeading|text|message|"
    "required|emptyText|emptyContent|tooltip|tooltipContent|searchPlaceholder|buttonText|content"
)
# What is written on the keys of a keyboard.
KEYS = {"Ctrl", "Alt", "Shift", "Space", "Esc", "Tab"}
COMMENT = re.compile(r"/\*.*?\*/|(?<![:\"'`])//[^\n]*", re.S)
POP_UP = re.compile(r"\b(?:setToast|updateToast|setPromiseToast|console\.\w+|new Error)\(")
NODE = re.compile(r"(?<![=\-])[>}]([^<>{}]*[A-Za-z][^<>{}]*)(?=[<{])")
NAMED = re.compile(rf"(?<![\w.])\"?(?:{NAMES})\"?\s*(?:=\s*\{{?|:)\s*(?:\([^()]*\)\s*=>\s*)?[\"`]([^\"`\n]+)[\"`]")
CHOICE = re.compile(r"(?:\?\?|\?|\|\|)\s*[\"`]([^\"`\n]+)[\"`](?:\s*:\s*[\"`]([^\"`\n]+)[\"`])?")
OTHERWISE = re.compile(r"\?\s*[\w(][^:?\n]*:\s*[\"`]([^\"`\n]+)[\"`]")
# The same on a line of its own, at the end of a longer choice.
LAST = re.compile(r"^\s*:\s*[\"`]([^\"`\n]+)[\"`]", re.M)
# Plane's tables of words that have no key. `ROLE_DETAILS` is the one with keys.
WORDS = re.compile(r"\bROLE(?=[\[)])|\bgetUserRole(?=\()")
META = re.compile(r"\bname: \"[^\"]*\", content: \"[^\"]*\"")
TEMPLATE = re.compile(r"`[^`]*`", re.S)
CODE = re.compile(
    r"[;=]|&&|\|\||^\s*(?:else|catch|finally|from|as|satisfies|extends|implements|const|export|"
    r"interface|type|function|try|switch)\b|^\s*[(),.:?&|\]\[\"]|\w\(|"
    r"\breturn\s*\(?\s*$|\bif \("
)


def blank(match):
    """The same number of lines, so that the line numbers stay right."""
    return re.sub(r"[^\n]", " ", match[0])


def without_calls(text):
    """`text` without the pop-up messages and errors in it."""
    for call in reversed(list(POP_UP.finditer(text))):
        depth, end = 0, call.end() - 1
        while end < len(text):
            depth += {"(": 1, ")": -1}.get(text[end], 0)
            end += 1
            if not depth:
                break
        text = text[: call.start()] + re.sub(r"[^\n]", " ", text[call.start() : end]) + text[end:]
    return text


def is_text(value):
    """A key, an address, a constant or a class is not for people. A word with a capital letter or a space is."""
    if value in {"ROLE", "getUserRole"}:
        return True
    value = re.sub(r"&\w+;", " ", re.sub(r"\$\{[^}]*\}", "", value)).strip()
    if not re.search(r"[a-z]{2}|[A-Z] ", value) or value.startswith("/") or value in KEYS:
        return False
    return not is_style(value) if " " in value else value[:1].isupper()


def is_style(value):
    """Class names, such as "flex items-center gap-2"."""
    words = value.split()
    return not re.search(r"[A-Z]", value) and 2 * sum("-" in word or ":" in word for word in words) >= len(words)


def collect(path):
    """[(line, text)] of one file."""
    source = path.read_text(encoding="utf-8")
    quiet = {i for i, line in enumerate(source.splitlines(), 1) if "od-text-ok:" in line}
    text = without_calls(META.sub(blank, COMMENT.sub(blank, source)))
    found = set()

    def add(match, group):
        value = match[group]
        if value and is_text(value):
            start = match.start(group) + len(value) - len(value.lstrip())
            line = text.count("\n", 0, start) + 1
            if not quiet & {line, line - 1}:
                found.add((line, re.sub(r"\s+", " ", value).strip()))

    if path.suffix == ".tsx":
        for match in NODE.finditer(TEMPLATE.sub(blank, text)):
            if re.search(r"[A-Za-z]{2}", match[1]) and not CODE.search(match[1]):
                line = text.count("\n", 0, match.start(1) + len(match[1]) - len(match[1].lstrip())) + 1
                if not quiet & {line, line - 1}:
                    found.add((line, re.sub(r"\s+", " ", match[1]).strip()))
    for match in NAMED.finditer(text):
        add(match, 1)
    for match in CHOICE.finditer(text):
        add(match, 1)
        add(match, 2)
    for match in (*OTHERWISE.finditer(text), *LAST.finditer(text)):
        add(match, 1)
    for match in WORDS.finditer(text):
        add(match, 0)
    return sorted(found)


def files(paths):
    for path in map(Path, paths):
        for file in sorted(path.rglob("*.ts*")) if path.is_dir() else [path]:
            name = file.resolve().relative_to(ROOT).as_posix()
            if not re.search(r"\.(test|stories|d)\.tsx?$|/(node_modules|dist|build)/", name) and name not in NOT_SHOWN:
                yield name, file


if __name__ == "__main__":
    options, paths = [a for a in sys.argv[1:] if a.startswith("--")], [a for a in sys.argv[1:] if not a.startswith("--")]
    texts = [(name, line, text) for name, file in files(paths) for line, text in collect(file)]
    if "--count" in options:
        for folder, count in sorted(Counter(name.rsplit("/", 1)[0] for name, _, _ in texts).items()):
            print(f"{count:4} {folder}")
    else:
        print("\n".join(f"{name}:{line}: {text}" for name, line, text in texts) or "No text outside the catalogue.")
    sys.exit(1 if "--check" in options and texts else 0)
