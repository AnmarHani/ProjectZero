# SPDX-License-Identifier: AGPL-3.0-only

import time

import pytest

from projectzero.core.errors import Invalid
from projectzero.core.svg_check import check

pytestmark = [pytest.mark.unit, pytest.mark.feature("branding")]

XLINK = 'xmlns:xlink="http://www.w3.org/1999/xlink"'


def svg(inside="", attributes="", before=""):
    return f'{before}<svg xmlns="http://www.w3.org/2000/svg" {XLINK} {attributes}>{inside}</svg>'.encode()


LOGO = svg(
    """
    <!-- Generator: a drawing program -->
    <title>Northwind</title>
    <defs>
      <linearGradient id="a" x1="0" x2="1" gradientTransform="rotate(45 .5 .5)">
        <stop offset="0" stop-color="#0B6B6B"/>
      </linearGradient>
      <linearGradient id="b" xlink:href="#a"/>
      <path id="shape" d="M0 0h24v24H0z"/>
      <clipPath id="clip"><use xlink:href="#shape" overflow="visible"/></clipPath>
    </defs>
    <g id="Layer_1" data-name="Layer 1" clip-path="url(#clip)" transform="translate(2,3)">
      <path d="M1 1h2" fill="url(#b)" style="fill-rule:evenodd;stroke:rgb(0, 10, 20)"/>
      <circle cx="3" cy="3" r="2" class="st0"/>
      <text x="1" y="2" font-family="'Segoe UI', sans-serif">نورث</text>
    </g>
    """,
    'viewBox="0 0 24 24" style="enable-background:new 0 0 24 24;" xml:space="preserve" version="1.1"',
    '﻿<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" '
    '"http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">\n',
)

ENTITIES = "".join(f'<!ENTITY e{n} "{f"&e{n - 1};" * 10}">' for n in range(1, 10))
BOMB = svg("<text>&e9;</text>", before=f'<!DOCTYPE svg [<!ENTITY e0 "ha">{ENTITIES}]>')
USES = "".join(f'<g id="u{n}">{f"""<use href="#u{n - 1}"/>""" * 10}</g>' for n in range(1, 10))

UNSAFE = {
    "script": svg("<script>alert(1)</script>"),
    "script of another kind": svg('<h:script xmlns:h="http://www.w3.org/1999/xhtml">alert(1)</h:script>'),
    "event": svg('<path d="M0 0" onclick="alert(1)"/>'),
    "event on the root": svg(attributes='onload="alert(1)"'),
    "HTML inside": svg('<foreignObject><body xmlns="http://www.w3.org/1999/xhtml"/></foreignObject>'),
    "outside link": svg('<use href="https://example.com/a.svg#b"/>'),
    "outside link, old way": svg('<use xlink:href="//example.com/a.svg#b"/>'),
    "script link": svg('<use href="javascript:alert(1)"/>'),
    "data link": svg('<use href="data:image/svg+xml;base64,PHN2Zy8+#a"/>'),
    "image": svg('<image href="#a"/>'),
    "link element": svg('<a href="#a"><path d="M0 0"/></a>'),
    "animation": svg('<use href="#a"><set attributeName="href" to="https://example.com"/></use>'),
    "style sheet": svg("<style>@import 'https://example.com/a.css';</style>"),
    "url in a style": svg('<path d="M0 0" style="fill:url(https://example.com/a)"/>'),
    "inside url in a style": svg('<path d="M0 0" style="fill:url(#a)"/>'),
    "escaped url in a style": svg(r'<path d="M0 0" style="fill:\75rl(https://example.com/a)"/>'),
    "image-set in a style": svg("""<path d="M0 0" style="mask:image-set('https://example.com/a' 1x)"/>"""),
    "outside url in an attribute": svg('<path d="M0 0" fill="url(https://example.com/a#b)"/>'),
    "another base": svg(attributes='xml:base="https://example.com/"'),
    "unknown attribute": svg('<path d="M0 0" filter="none"/>'),
    "instruction before": svg(before='<?xml-stylesheet href="https://example.com/a.css"?>'),
    "instruction inside": svg("<?php echo 1 ?>"),
    "instruction after": svg() + b"<?php echo 1 ?>",
    "entity bomb": BOMB,
    "entity bomb in an attribute": BOMB.replace(b"<text>&e9;</text>", b'<text class="&e9;"/>'),
    "entity from a file": svg("<text>&a;</text>", before='<!DOCTYPE svg [<!ENTITY a SYSTEM "file:///etc/passwd">]>'),
    "attribute by default": svg(before='<!DOCTYPE svg [<!ATTLIST svg onload CDATA "alert(1)">]>'),
    "outside declarations": svg(before='<!DOCTYPE svg SYSTEM "https://example.com/a.dtd">'),
    "shapes in shapes in shapes": svg('<path id="u0" d="M0 0"/>' + USES),
    "the same, with an ID that is used twice": svg('<path id="u0" d="M0 0"/>' + USES + '<g id="u9"/><g id="u8"/>'),
    "a shape in itself": svg('<g id="a"><use href="#a"/></g>'),
    "another encoding": svg("<script/>", before='<?xml version="1.0" encoding="utf-16"?>').decode().encode("utf-16"),
    "no namespace": b"<svg><path d='M0 0'/></svg>",
    "HTML": b"<html><svg xmlns='http://www.w3.org/2000/svg'/></html>",
    "broken": b"<svg xmlns='http://www.w3.org/2000/svg'><path>",
    "nothing": b"",
}


def test_a_plain_logo_passes():
    assert check(LOGO) is None


@pytest.mark.parametrize("name", UNSAFE)
def test_anything_besides_drawing_is_refused(name):
    start = time.monotonic()
    with pytest.raises(Invalid) as refusal:
        check(UNSAFE[name])
    assert refusal.value.code == "logo_unsafe"
    assert time.monotonic() - start < 2


def test_what_the_file_says_about_its_encoding_changes_nothing():
    """Served as UTF-8, this is text to the browser. It has to be text here too."""
    assert check(svg("<title>+ADw-script/+AD4-</title>", before='<?xml version="1.0" encoding="utf-7"?>')) is None
