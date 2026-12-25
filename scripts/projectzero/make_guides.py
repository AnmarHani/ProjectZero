#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Make the guides in docs/guides from the help articles inside the app, so that nothing is written twice.

    python3 scripts/projectzero/make_guides.py           writes docs/guides/en and docs/guides/ar
    python3 scripts/projectzero/make_guides.py --check   changes nothing, exits with 1 if a guide is behind its articles

A guide is a group of articles. It starts with the pictures of `PICTURES` that are there, see
packages/projectzero-e2e/pictures. The pages in docs/guides/more are written by hand.
"""

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HELP = ROOT / "apps/api/projectzero/ai/assistant/help"
GUIDES = ROOT / "docs/guides"
IMAGES = ROOT / "docs/images/screens"
SHOWN = ROOT / "apps/web/public/help"

# The picture at the head of each guide.
PICTURES = {
    "start": "your-work",
    "work": "timeline",
    "requests": "requests",
    "forms": "form",
    "docs": "docs",
    "dashboards": "dashboard",
    "automations": "automation",
    "time": "meetings",
    "assistant": "assistant",
    "account": "notices",
    "setting_up": "setup",
    "people": "people",
    "departments": "request-type",
    "mail": "email",
    "ai": "ai",
    "server": "home",
    "security": "audit",
}
WORDS = {
    "en": {
        "title": "Guides",
        "intro": "Short instructions for everything in ProjectZero. The same texts are in the app under **Help**.",
        "for_all": "For everyone",
        "for_admins": "For admins",
        "more": "In more depth",
        "back": "All guides",
        "other": ("ar", "بالعربية"),
    },
    "ar": {
        "title": "الأدلة",
        "intro": "تعليمات قصيرة لكل ما في ProjectZero. النصوص نفسها موجودة في التطبيق ضمن **المساعدة**.",
        "for_all": "للجميع",
        "for_admins": "للمسؤولين",
        "more": "بتفصيل أكثر",
        "back": "جميع الأدلة",
        "other": ("en", "In English"),
    },
}


def article(language, key):
    """The title and the body of a help article."""
    head, body = (HELP / language / f"{key}.md").read_text(encoding="utf-8").removeprefix("---\n").split("\n---\n", 1)
    return re.search(r"^title: (.+)$", head, re.M)[1], body.strip()


def picture(name, language, title):
    """A picture in the reader's theme, or nothing while it has not been taken."""
    light, dark = (IMAGES / f"{name}-{language}-{theme}.webp" for theme in ("light", "dark"))
    if not light.exists():
        return ""
    image = f'<img src="../../images/screens/{light.name}" alt="{title}">'
    if not dark.exists():
        return image + "\n\n"
    source = f'<source media="(prefers-color-scheme: dark)" srcset="../../images/screens/{dark.name}">'
    return f"<picture>\n  {source}\n  {image}\n</picture>\n\n"


def clip(name, language, title):
    """The recording that the help shows with this article, when it was also made as a GIF."""
    path = f"images/clips/{name}-{language}.gif"
    return f"![{title}](../../{path})\n\n" if (ROOT / "docs" / path).exists() else ""


def still(name, language, title):
    """The picture of the screen that the help shows with this article: its still, or the first picture of its clip."""
    light, dark = (SHOWN / f"{name}-{language}-{theme}.webp" for theme in ("light", "dark"))
    if not light.exists():
        return ""
    image = f'<img src="../../../apps/web/public/help/{light.name}" alt="{html.escape(title)}">'
    source = f'<source media="(prefers-color-scheme: dark)" srcset="../../../apps/web/public/help/{dark.name}">'
    return f"<picture>\n  {source}\n  {image}\n</picture>\n\n" if dark.exists() else image + "\n\n"


def right_to_left(language, text):
    return f'<div dir="rtl">\n\n{text}\n</div>\n' if language == "ar" else text


def guides():
    """(path, text) of every guide."""
    groups = json.loads((HELP / "catalogue.json").read_text(encoding="utf-8"))["groups"]
    for language, words in WORDS.items():
        titles = json.loads((ROOT / f"apps/api/projectzero/locale/{language}/help.json").read_text(encoding="utf-8"))
        lists = {False: [], True: []}
        for group in groups:
            key, name = group["key"], group["key"].replace("_", "-")
            title = titles[f"group.{key}"]
            articles = [(*article(language, each), each, group["articles"][each]) for each in group["articles"]]
            parts = [
                f"## {head}\n\n{clip(each, language, head) or still(entry.get('clip', each), language, head)}{body}\n"
                for head, body, each, entry in articles
            ]
            text = f"# {title}\n\n{picture(PICTURES.get(key, key), language, title)}" + "\n".join(parts)
            yield f"{language}/{name}.md", right_to_left(language, f"{text}\n[{words['back']}](README.md)\n")
            lists[group.get("admins", False)].append(f"- [{title}]({name}.md)")
        other, name = words["other"]
        text = [f"# {words['title']}", f"{words['intro']} [{name}](../{other}/README.md)"]
        text += [f"## {words['for_all']}", "\n".join(lists[False]), f"## {words['for_admins']}", "\n".join(lists[True])]
        if language == "en":
            deep = sorted((GUIDES / "more").glob("*.md"))
            rows = [f"- [{each.read_text(encoding='utf-8').splitlines()[0][2:]}](../more/{each.name})" for each in deep]
            text += [f"## {words['more']}", "\n".join(rows)]
        yield f"{language}/README.md", right_to_left(language, "\n\n".join(text) + "\n")


def missing_clips():
    """The recordings and stills that the help shows and nobody made. In the browser tests `pictures/record.ts` makes
    the recordings, and `pictures/stills.ts` a still of the screen for each article without one."""
    groups = json.loads((HELP / "catalogue.json").read_text(encoding="utf-8"))["groups"]
    articles = {key: each for group in groups for key, each in group["articles"].items()}
    clips = [each["clip"] for each in articles.values() if "clip" in each]
    stills = [key for key, each in articles.items() if "clip" not in each]
    both = [(language, theme) for language in WORDS for theme in ("light", "dark")]
    files = [f"{clip}-{language}-{theme}.{kind}" for clip in clips for language, theme in both for kind in ("mp4", "webp")]
    files += [f"{key}-{language}-{theme}.webp" for key in stills for language, theme in both]
    return [name for name in files if not (SHOWN / name).exists()]


def main():
    wanted = dict(guides())
    there = {f"{file.parent.name}/{file.name}" for language in WORDS for file in (GUIDES / language).glob("*.md")}
    behind = [name for name, text in wanted.items() if name not in there or (GUIDES / name).read_text("utf-8") != text]
    left = there - wanted.keys()
    if "--check" in sys.argv:
        for name in (*behind, *left):
            print(f"docs/guides/{name} does not match the help articles: python3 scripts/projectzero/make_guides.py")
        clips = missing_clips()
        for name in clips:
            print(f"apps/web/public/help/{name} is named in the help and does not exist")
        sys.exit(bool(behind or left or clips))
    for name in left:
        (GUIDES / name).unlink()
    for name in behind:
        (GUIDES / name).parent.mkdir(parents=True, exist_ok=True)
        (GUIDES / name).write_text(wanted[name], encoding="utf-8")
    print(f"{len(wanted)} guides, {len(behind)} written, {len(left)} removed")


if __name__ == "__main__":
    main()
