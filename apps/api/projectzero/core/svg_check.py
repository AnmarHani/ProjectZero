# SPDX-License-Identifier: AGPL-3.0-only

"""Refuses an SVG with anything in it besides drawing. Nothing is removed: a file passes as it is or not at all."""

import re

from lxml import etree

from projectzero.core.errors import Invalid

SVG = "{http://www.w3.org/2000/svg}"
HREF = {"href", "{http://www.w3.org/1999/xlink}href"}

ELEMENTS = {
    SVG + name
    for name in (
        "svg g defs symbol use title desc path rect circle ellipse line polyline polygon text tspan "
        "linearGradient radialGradient stop clipPath mask"
    ).split()
}
ATTRIBUTES = {
    *HREF,
    "{http://www.w3.org/XML/1998/namespace}lang",
    "{http://www.w3.org/XML/1998/namespace}space",
    *"""
    id class style lang version baseProfile viewBox preserveAspectRatio data-name enable-background
    role focusable aria-label aria-labelledby aria-hidden

    width height x y x1 y1 x2 y2 dx dy cx cy r rx ry fx fy fr d points pathLength rotate textLength lengthAdjust
    transform transform-origin offset gradientUnits gradientTransform spreadMethod clipPathUnits maskUnits
    maskContentUnits

    fill fill-opacity fill-rule stroke stroke-width stroke-opacity stroke-linecap stroke-linejoin stroke-miterlimit
    stroke-dasharray stroke-dashoffset stop-color stop-opacity color opacity clip-path clip-rule mask mask-type
    display visibility overflow paint-order vector-effect isolation mix-blend-mode color-interpolation
    color-rendering shape-rendering text-rendering image-rendering

    font-family font-size font-weight font-style font-variant font-stretch letter-spacing word-spacing text-anchor
    text-decoration dominant-baseline alignment-baseline baseline-shift direction unicode-bidi writing-mode
    """.split(),
}
# Everything that looks like a function in an attribute. Others, above all `url`, could load something.
FUNCTIONS = {"", "matrix", "translate", "scale", "rotate", "skewx", "skewy", "rgb", "rgba", "hsl", "hsla"}
FUNCTION = re.compile(r"(?<![\w-])([\w-]*)\(")
INSIDE = re.compile(r"#[\w.:-]+")
URL_INSIDE = re.compile(r"""url\(\s*(["']?)#([\w.:-]+)\1\s*\)""")
# A DOCTYPE that only names the kind of file is common and harmless. All other declarations can hide content from this
# check, or grow without end when the file is read.
DECLARATION = re.compile(r"""<!(?!--|\[CDATA\[|DOCTYPE\s+svg(\s+PUBLIC\s+"[^"]*"\s+"[^"]*")?\s*>)""")

# More shapes than any logo has. A few lines can ask for billions when shapes are repeated inside repeated ones.
MAX_DRAWN = 50_000


def check(data):
    """Raises `logo_unsafe` unless the file is an SVG with nothing but drawing in it.

    It is read as UTF-8 whatever it says about itself, so serve it with `charset=utf-8`: the browser then sees what
    was checked here.
    """
    try:
        if DECLARATION.search(data.decode("utf-8")):
            raise _unsafe()
        parser = etree.XMLParser(encoding="utf-8", resolve_entities=False, no_network=True, load_dtd=False)
        root = etree.fromstring(data, parser)
    except (UnicodeDecodeError, etree.XMLSyntaxError):
        raise _unsafe() from None
    if root.tag != SVG + "svg":
        raise _unsafe()
    for node in (*root.itersiblings(preceding=True), *root.iter(), *root.itersiblings()):
        if node.tag is not etree.Comment and not _is_drawing(node):
            raise _unsafe()
    by_id = {}
    for element in root.iter(etree.Element):
        by_id.setdefault(element.get("id"), element)  # of two with one ID, browsers take the first
    try:
        _count(root, by_id, [0])
    except RecursionError:  # a shape that contains itself
        raise _unsafe() from None


def _is_drawing(node):
    # Instructions and references to entities are nodes too. Their tag is a function.
    return node.tag in ELEMENTS and all(_is_harmless(name, value) for name, value in node.attrib.items())


def _is_harmless(name, value):
    if name in HREF:
        return INSIDE.fullmatch(value.strip()) is not None
    if name != "style":
        value = URL_INSIDE.sub("", value)
    # A backslash can write the name of a function in another way.
    return name in ATTRIBUTES and "\\" not in value and {f.lower() for f in FUNCTION.findall(value)} <= FUNCTIONS


def _count(element, by_id, drawn):
    """Count what a browser draws, with everything that each element refers to."""
    drawn[0] += 1
    if drawn[0] > MAX_DRAWN:
        raise _unsafe()
    parts = [*element.iterchildren(etree.Element)]
    for name, value in element.attrib.items():
        names = [value.strip()[1:]] if name in HREF else [found[1] for found in URL_INSIDE.findall(value)]
        parts += [by_id[name] for name in names if name in by_id]
    for part in parts:
        _count(part, by_id, drawn)


def _unsafe():
    return Invalid("logo_unsafe", message_key="branding.logo_unsafe")
