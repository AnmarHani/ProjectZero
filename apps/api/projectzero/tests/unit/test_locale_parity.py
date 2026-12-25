# SPDX-License-Identifier: AGPL-3.0-only

import json
import re

import pytest

from projectzero.core.i18n import LOCALE_DIR, LOCALES, catalogue

pytestmark = [pytest.mark.unit, pytest.mark.feature("arabic")]

FEATURES = sorted({path.stem for locale in LOCALES for path in (LOCALE_DIR / locale).glob("*.json")})


def placeholders(text):
    return sorted(re.findall(r"\{(\w+)\}", text))


@pytest.mark.parametrize("feature", FEATURES)
def test_both_languages_have_the_same_texts(feature):
    english, arabic = catalogue("en", feature), catalogue("ar", feature)
    assert english.keys() == arabic.keys()
    for key, text in english.items():
        assert text.strip() and arabic[key].strip(), f"{feature}.{key} is empty"
        assert placeholders(text) == placeholders(arabic[key]), f"{feature}.{key} has different placeholders"


@pytest.mark.parametrize(
    "path", sorted(LOCALE_DIR.glob("*/*.json")), ids=lambda path: f"{path.parent.name}/{path.stem}"
)
def test_no_text_hides_another_of_the_same_name(path):
    def names(pairs):
        assert len(pairs) == len(dict(pairs)), [name for name, _ in pairs]
        return dict(pairs)

    json.loads(path.read_text(), object_pairs_hook=names)
