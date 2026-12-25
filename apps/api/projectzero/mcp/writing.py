# SPDX-License-Identifier: AGPL-3.0-only

"""Texts between the HTML that is kept and the Markdown that agents read and write: headings, lists, checklists, quotes,
code, links, bold, italic and struck-through words."""

import re
from html import escape
from uuid import uuid4

from bs4 import BeautifulSoup, NavigableString

from projectzero.ai.clean import from_html

LINE = re.compile(r"(?P<indent>\s*)(?P<mark>[-*+]|\d{1,9}[.)])\s+(?:\[(?P<box>[ xX])\]\s+)?(?P<text>.*)")
HEADING = re.compile(r"(#{1,6})\s+(.*)")
RULE = re.compile(r"\s*([-*_])(\s*\1){2,}\s*")
FENCE = "```"
WHOLE = re.compile(r"(`[^`\n]+`|\[[^\[\]\n]{1,1000}\]\((?:https?://|mailto:|/)[^\s()]{1,2000}\))")
# Each looks 500 characters ahead at most, so that a line full of stars takes no longer than another.
MARKS = [
    (re.compile(rf"(?<![\w{mark[-1]}]){mark}(?=\S)(.{{1,500}}?)(?<=\S){mark}(?![\w{mark[-1]}])"), rf"<{tag}>\1</{tag}>")
    for mark, tag in ((r"\*\*", "strong"), ("__", "strong"), ("~~", "s"), (r"\*", "em"), ("_", "em"))
]


def to_html(text):
    lines, html, at = text.replace("\r\n", "\n").split("\n"), [], 0
    while at < len(lines):
        line, start = lines[at], at
        at += 1
        if not line.strip():
            continue
        if line.lstrip().startswith(FENCE):
            while at < len(lines) and lines[at].strip() != FENCE:
                at += 1
            code = "\n".join(lines[start + 1 : at])
            html.append(f"<pre><code>{escape(code)}</code></pre>")
            at += 1
        elif heading := HEADING.fullmatch(line):
            size = len(heading[1])
            html.append(f"<h{size}>{_inline(heading[2].strip())}</h{size}>")
        elif RULE.fullmatch(line):
            html.append("<hr>")
        elif LINE.fullmatch(line):
            while at < len(lines) and lines[at].strip() and (LINE.fullmatch(lines[at]) or lines[at][0].isspace()):
                at += 1
            html.append(_lists(lines[start:at]))
        elif line.startswith(">"):
            while at < len(lines) and lines[at].startswith(">"):
                at += 1
            html.append(f"<blockquote>{_paragraph(each[1:].strip() for each in lines[start:at])}</blockquote>")
        else:
            while at < len(lines) and lines[at].strip() and not _begins(lines[at]):
                at += 1
            html.append(_paragraph(lines[start:at]))
    return "".join(html) or "<p></p>"


_UNTOUCHED = re.compile(r"(<pre>.*?</pre>|<code>.*?</code>|<a .*?</a>)", re.DOTALL)
_CALL = r"(?<![\w/.@])@"


def called_in(text):
    """The first word after each "@"."""
    return list(dict.fromkeys(re.findall(rf"{_CALL}([^\W\d_][\w'-]*)", text)))


def with_mentions(html, people):
    """What `to_html` made, where "@" and the whole name of a person, or "@person:<ID>", names them, so that they get a
    notice. `people` is `{ID: name}`. Two people of one name are named by ID only. Gives the text, the IDs, and the
    words after "@" that name nobody."""
    names = [name.casefold() for name in people.values()]
    known = {name.casefold(): id for id, name in people.items() if names.count(name.casefold()) == 1}
    known |= {f"person:{id}": id for id in people}
    parts = _UNTOUCHED.split(html)
    # The longest first: "Lina Haddad" before "Lina".
    each = "|".join(re.escape(escape(name)) for name in sorted(known, key=len, reverse=True))
    by_words, found = {escape(name): id for name, id in known.items()}, []

    def mention(match):
        found.append(id := by_words[match[1].casefold()])
        whom = f'entity_identifier="{id}" entity_name="user_mention"'
        return f'<mention-component id="{uuid4()}" {whom}></mention-component>'

    if known:
        parts[::2] = [re.sub(rf"{_CALL}({each})(?!\w)", mention, part, flags=re.IGNORECASE) for part in parts[::2]]
    return "".join(parts), list(dict.fromkeys(found)), called_in(" ".join(parts[::2]))


def _begins(line):
    fence = line.lstrip().startswith(FENCE)
    return fence or line.startswith(">") or any(form.fullmatch(line) for form in (HEADING, RULE, LINE))


def _paragraph(lines):
    return f"<p>{'<br>'.join(_inline(line.strip()) for line in lines)}</p>"


def _lists(lines):
    """One open list for each step to the right."""
    html, open_lists = [], []
    for line in lines:
        item = LINE.fullmatch(line)
        if not item:
            html.append(f"<p>{_inline(line.strip())}</p>")
            continue
        indent, box = len(item["indent"].expandtabs(4)), item["box"]
        kind = "tasks" if box else "ol" if item["mark"][0].isdigit() else "ul"
        while open_lists and open_lists[-1][0] > indent and len(open_lists) > 1:
            html.append(_end(open_lists.pop()))
        if open_lists and indent <= open_lists[-1][0] and kind != open_lists[-1][1]:
            html.append(_end(open_lists.pop()))
        if not open_lists or (indent > open_lists[-1][0] and len(open_lists) < 8):
            open_lists.append((indent, kind))
            html.append('<ul data-type="taskList">' if kind == "tasks" else f"<{kind}>")
        else:
            html.append("</li>")
        checked = f' data-type="taskItem" data-checked="{str(box in "xX").lower()}"' if box else ""
        html.append(f"<li{checked}><p>{_inline(item['text'].strip())}</p>")
    return "".join(html + [_end(each) for each in reversed(open_lists)])


def _end(opened):
    return "</li></ol>" if opened[1] == "ol" else "</li></ul>"


def _inline(text):
    html = []
    for part in WHOLE.split(text):
        if len(part) > 2 and part[0] == part[-1] == "`":
            html.append(f"<code>{escape(part[1:-1])}</code>")
        elif WHOLE.fullmatch(part):
            words, address = part[1:-1].split("](", 1)
            html.append(f'<a href="{escape(address)}">{_marked(words)}</a>')
        else:
            html.append(_marked(part))
    return "".join(html)


def _marked(text):
    text = escape(text, quote=False)
    for form, tags in MARKS:
        text = form.sub(tags, text)
    return text


# And back

SPANS = {"strong": "**", "b": "**", "em": "*", "i": "*", "s": "~~", "del": "~~"}
HEADINGS = {f"h{size}": "#" * size for size in range(1, 7)}
PICTURES = {"img", "image-component"}
BLOCKS = {"p", "div", "ul", "ol", "li", "blockquote", "pre", "hr", "table", *HEADINGS}
KNOWN = {*BLOCKS, *SPANS, "a", "br", "code", "span", "u", "label", "input"} - {"table"}


def _soup(html):
    return BeautifulSoup(html or "", "html.parser")


def would_lose(html):
    """Whether writing the text as Markdown takes something away, such as a picture, a table or the notice to
    somebody who is mentioned."""
    return any(tag.name not in KNOWN for tag in _soup(html).find_all(True))


def to_markdown(html, names=None):
    """`names` is {ID: name} of the people that a text may mention."""
    if not html:
        return ""
    try:
        return re.sub(r"\n{3,}", "\n\n", _blocks(_soup(html), names or {})).strip()
    except RecursionError:
        return from_html(html)


def _blocks(node, names):
    parts, words = [], []

    def end_of_words():
        if text := "".join(words).strip():
            parts.append(text)
        words.clear()

    for child in node.children:
        if getattr(child, "name", None) in BLOCKS:
            end_of_words()
            parts.append(_block(child, names))
        else:
            words.append(_words(child, names))
    end_of_words()
    return "\n\n".join(part for part in parts if part)


def _block(node, names):
    match node.name:
        case "ul" | "ol":
            return "\n".join(_items(node, names))
        case "hr":
            return "---"
        case "pre":
            return f"{FENCE}\n{node.get_text()}\n{FENCE}"
        case "blockquote":
            return "\n".join(f"> {line}" for line in _blocks(node, names).split("\n"))
        case "table":
            rows = ([_cell(cell, names) for cell in row.find_all(["td", "th"])] for row in node.find_all("tr"))
            return "\n".join(f"| {' | '.join(cells)} |" for cells in rows)
        case name if name in HEADINGS:
            return f"{HEADINGS[name]} {_line(node, names)}"
    return _blocks(node, names)


def _items(node, names):
    for number, item in enumerate(node.find_all("li", recursive=False), 1):
        mark = f"{number}. " if node.name == "ol" else "- "
        if (checked := item.get("data-checked")) is not None:
            mark += "[x] " if checked == "true" else "[ ] "
        text = _blocks(item, names).replace("\n\n", "\n")
        yield mark + text.replace("\n", "\n  ")


def _line(node, names):
    return " ".join("".join(_words(child, names) for child in node.children).split())


def _cell(node, names):
    return " ".join(_blocks(node, names).split())


def _words(node, names):
    if isinstance(node, NavigableString):
        # A comment or a declaration is a string of another class.
        return str(node) if type(node) is NavigableString else ""
    if node.name == "br":
        return "\n"
    if node.name in PICTURES:
        return "[picture]"
    if node.name == "mention-component":
        return f"@{names.get(node.get('entity_identifier'), 'somebody')}"
    if node.name in ("script", "style"):
        return ""
    text = "".join(_words(child, names) for child in node.children)
    if not text.strip():
        return text
    if node.name == "code":
        return f"`{text}`"
    if node.name == "a" and (address := node.get("href")):
        return address if address == text else f"[{text}]({address})"
    if mark := SPANS.get(node.name):
        return f"{mark}{text.strip()}{mark}"
    return text
