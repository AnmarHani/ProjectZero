# SPDX-License-Identifier: AGPL-3.0-only

"""From the organization's one colour to the accent colours of both themes, by the rules of docs/design-ui.md 2.2.

A shade keeps the hue and the chroma of the colour in OKLCH and changes the lightness. Where a screen cannot show a
shade, its chroma is reduced until it can.
"""

from math import atan2, cbrt, cos, hypot, sin

DEFAULT_SEED = "#0B6B6B"
CANVAS = "#F2F2F3"  # what the app stands on in the light theme
RAISED = "#222425"  # the lightest surface with accent text on it in the dark theme
READABLE = 4.5
STEP = 0.005


def check(seed):
    """Whether the colour can be read on the app background, and if not, the nearest shade of it that can."""
    ok = contrast(seed, CANVAS) >= READABLE
    return ok, None if ok else _fill(*_to_oklch(seed))[0]


def tokens(seed):
    """{"light": {CSS property: colour}, "dark": {...}}"""
    lightness, chroma, hue = _to_oklch(seed)

    shade, at = _fill(lightness, chroma, hue)
    # A colour that is nearly black gets lighter under the pointer instead.
    hover, pressed = (0.22, 0.30) if at < 0.2 else (-0.06, -0.12)
    light = _named(
        fill=seed.upper() if check(seed)[0] else shade,
        hover=_shade(at + hover, chroma, hue),
        pressed=_shade(at + pressed, chroma, hue),
        text=_shade(at - 0.06, chroma, hue),
        subtle=_shade(0.97, chroma * 0.14, hue),
        subtle_hover=_shade(0.943, chroma * 0.29, hue),
        border=_shade(0.90, chroma * 0.5, hue),
    )

    at = 0.8
    while contrast("#FAFAFA", _shade(at, chroma, hue)) < 4.6:
        at -= STEP
    soft = min(chroma, 0.13)
    subtle_hover = _shade(0.30, soft * 0.45, hue)
    text = at
    while min(contrast(_shade(text, chroma, hue), under) for under in (RAISED, subtle_hover)) < READABLE:
        text += STEP
    dark = _named(
        fill=_shade(at, chroma, hue),
        hover=_shade(at - 0.02, chroma, hue),
        pressed=_shade(at - 0.05, chroma, hue),
        text=_shade(text, chroma, hue),
        subtle=_shade(0.25, soft * 0.36, hue),
        subtle_hover=subtle_hover,
        border=_shade(0.40, soft * 0.6, hue),
    )
    return {"light": light, "dark": dark}


def contrast(one, other):
    """From 1 to 21, as WCAG 2 defines it."""
    darker, lighter = sorted(
        0.2126 * red + 0.7152 * green + 0.0722 * blue for red, green, blue in (_to_linear(one), _to_linear(other))
    )
    return (lighter + 0.05) / (darker + 0.05)


def _fill(lightness, chroma, hue):
    """The colour, or the nearest darker shade that can be read on the app background, and its lightness."""
    while contrast(colour := _shade(lightness, chroma, hue), CANVAS) < READABLE:
        lightness -= STEP
    return colour, lightness


def _named(*, fill, hover, pressed, text, subtle, subtle_hover, border):
    return {
        "--brand-default": fill,
        "--bg-accent-primary": fill,
        "--border-accent-strong": fill,
        "--bg-accent-primary-hover": hover,
        "--bg-accent-primary-active": pressed,
        "--txt-accent-primary": text,
        "--txt-accent-secondary": text,
        "--txt-link-primary": text,
        "--txt-icon-accent-primary": text,
        "--brand-200": subtle,
        "--bg-accent-subtle": subtle,
        "--brand-300": subtle_hover,
        "--bg-accent-subtle-hover": subtle_hover,
        "--border-accent-subtle": border,
    }


def _shade(lightness, chroma, hue):
    lightness = min(1, max(0, lightness))
    if not _fits(lightness, chroma, hue):
        fits, too_much = 0, chroma
        for _ in range(20):
            middle = (fits + too_much) / 2
            if _fits(lightness, middle, hue):
                fits = middle
            else:
                too_much = middle
        chroma = fits
    return _to_hex(_from_oklch(lightness, chroma, hue))


def _fits(*oklch):
    return all(-1e-4 <= channel <= 1 + 1e-4 for channel in _from_oklch(*oklch))


def _to_linear(colour):
    channels = (int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return [channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4 for channel in channels]


def _to_hex(linear):
    channels = (min(1, max(0, channel)) for channel in linear)
    coded = (12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055 for c in channels)
    return "#" + "".join(f"{round(channel * 255):02X}" for channel in coded)


# The numbers are those of Björn Ottosson's definition of Oklab.
def _to_oklch(colour):
    r, g, b = _to_linear(colour)
    long = cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    medium = cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    short = cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    lightness = 0.2104542553 * long + 0.7936177850 * medium - 0.0040720468 * short
    a = 1.9779984951 * long - 2.4285922050 * medium + 0.4505937099 * short
    b = 0.0259040371 * long + 0.7827717662 * medium - 0.8086757660 * short
    return lightness, hypot(a, b), atan2(b, a)


def _from_oklch(lightness, chroma, hue):
    a, b = chroma * cos(hue), chroma * sin(hue)
    long = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
    medium = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
    short = (lightness - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (
        4.0767416621 * long - 3.3077115913 * medium + 0.2309699292 * short,
        -1.2684380046 * long + 2.6097574011 * medium - 0.3413193965 * short,
        -0.0041960863 * long - 0.7034186147 * medium + 1.7076147010 * short,
    )
