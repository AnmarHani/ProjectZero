# SPDX-License-Identifier: AGPL-3.0-only

from itertools import product

import pytest

from orgdesk.core.brand_colour import CANVAS, DEFAULT_SEED, check, contrast, tokens

pytestmark = [pytest.mark.unit, pytest.mark.fr("FR-01.4")]

# "Checked results" of docs/design-ui.md 2.2: light fill, light accent text, dark fill, dark accent text.
CHECKED = {
    "#0B6B6B": ("#0B6B6B", "#005959", "#287D7D", "#51A2A1"),
    "#006399": ("#006399", "#00527F", "#2376AE", "#4E9DD7"),
    "#7A1F3D": ("#7A1F3D", "#67082E", "#B2526C", "#D8758D"),
    "#0B1F4B": ("#0B1F4B", "#020F3A", "#5872A6", "#7A95CB"),
    "#F5B400": ("#906800", "#7A5800", "#946B00", "#BF8B00"),
}


def channels(colour):
    return [int(colour[i : i + 2], 16) for i in (1, 3, 5)]


@pytest.mark.parametrize("seed", CHECKED)
def test_the_five_checked_colours(seed):
    found = [
        tokens(seed)[theme][role] for theme in ("light", "dark") for role in ("--brand-default", "--txt-link-primary")
    ]
    for colour, expected in zip(found, CHECKED[seed], strict=True):
        assert all(abs(a - b) <= 1 for a, b in zip(channels(colour), channels(expected), strict=True)), found


def test_both_themes_set_the_same_properties():
    both = tokens(DEFAULT_SEED)
    assert both["light"].keys() == both["dark"].keys()
    assert tokens("#0b6b6b") == both


def test_a_pale_colour_gets_a_readable_suggestion():
    assert check(DEFAULT_SEED) == (True, None)
    ok, suggestion = check("#FFF3B0")
    assert not ok
    assert contrast(suggestion, CANVAS) >= 4.5
    assert check(suggestion) == (True, None)
    assert tokens("#FFF3B0")["light"]["--bg-accent-primary"] == suggestion


def test_texts_can_be_read_whatever_colour_is_chosen():
    for parts in product(("00", "66", "AA", "FF"), repeat=3):
        seed = "#" + "".join(parts)
        light, dark = tokens(seed)["light"], tokens(seed)["dark"]
        pairs = [
            ("#FFFFFF", light["--bg-accent-primary"]),
            ("#FFFFFF", light["--bg-accent-primary-hover"]),
            ("#FFFFFF", light["--bg-accent-primary-active"]),
            (light["--txt-accent-primary"], light["--bg-accent-subtle-hover"]),
            ("#FAFAFA", dark["--bg-accent-primary"]),
            ("#FAFAFA", dark["--bg-accent-primary-active"]),
            (dark["--txt-accent-primary"], dark["--bg-accent-subtle"]),
            (dark["--txt-accent-primary"], dark["--bg-accent-subtle-hover"]),
            (dark["--txt-accent-primary"], "#222425"),
        ]
        assert min(contrast(*pair) for pair in pairs) >= 4.5, seed
