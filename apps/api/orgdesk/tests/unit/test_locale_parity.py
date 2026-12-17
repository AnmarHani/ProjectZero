# SPDX-License-Identifier: AGPL-3.0-only

import re

import pytest

from orgdesk.core.i18n import LOCALE_DIR, LOCALES, catalogue

pytestmark = [pytest.mark.unit, pytest.mark.fr("FR-07.6")]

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
