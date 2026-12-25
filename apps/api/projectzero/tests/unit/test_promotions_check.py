# SPDX-License-Identifier: AGPL-3.0-only

import importlib.util
import json
import os
from pathlib import Path

import pytest

pytestmark = [pytest.mark.unit, pytest.mark.feature("branding")]

# The test container holds only apps/api, so deployments/projectzero/test-api.sh mounts the repository, named here.
REPO = Path(os.environ.get("PROJECTZERO_REPO") or Path(__file__).resolve().parents[5])
PAGE = "apps/web/components/page.tsx"


@pytest.fixture(scope="module")
def check():
    spec = importlib.util.spec_from_file_location("check_promotions", REPO / "scripts/projectzero/check_promotions.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.check


@pytest.fixture
def tree(tmp_path):
    """A small repository that passes: one page with an accepted link, and one Plane email with a replacement."""

    def write(files):
        for file, content in files.items():
            path = tmp_path / file
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        return tmp_path

    write(
        {
            PAGE: 'const help = "https://docs.example.org/a";\n',
            "apps/api/templates/emails/hello.html": "<p>Plane</p>",
            "apps/api/projectzero/templates/emails/hello.html": "<p>Hello</p>",
            "apps/api/projectzero/templates/emails/NEVER_SENT.md": "- `old.html`: nothing sends it.\n",
            "scripts/projectzero/outside-links.json": json.dumps(
                [{"file": PAGE, "match": {"docs.example.org": 1}, "reason": "The organization's help."}]
            ),
        }
    )
    return write


def test_the_product_has_no_promotions(check):
    assert check(REPO) == []


def test_an_accepted_link_and_a_replaced_email_pass(check, tree):
    assert check(tree({})) == []


@pytest.mark.parametrize(
    ("file", "content", "problem"),
    [
        ("apps/web/app/new.tsx", 'href="https://plane.so/pricing"', "app/new.tsx:1: 'plane.so' is not in"),
        ("apps/admin/app/new.tsx", 'href="mailto:support@plane.so"', "app/new.tsx:1: 'plane.so' is not in"),
        ("packages/i18n/src/locales/en/new.json", '{"a": "Upgrade now"}', "en/new.json:1: 'upgrade' is not in"),
        (PAGE, '"https://docs.example.org/a" "https://docs.example.org/b"', "is there 2 times, 1 accepted"),
        (PAGE, "", "is there 0 times, 1 accepted"),
        ("apps/web/app/new.tsx", "\n<StarUsOnGitHubLink />", "app/new.tsx:2: uses StarUsOnGitHubLink"),
        (
            "apps/web/app/routes/core.ts",
            '"./(settings)/(workspace)/billing/page.tsx"',
            "uses (workspace)/billing/page.tsx",
        ),
        ("apps/api/templates/emails/new.html", "<p>New in this version</p>", "new.html: has no replacement"),
        (
            "scripts/projectzero/outside-links.json",
            json.dumps([{"file": PAGE, "match": {"docs.example.org": 1}, "reason": " "}]),
            "no reason",
        ),
    ],
)
def test_whatever_is_new_is_named(check, tree, file, content, problem):
    found = check(tree({file: content}))
    assert len(found) == 1
    assert problem in found[0]


def test_other_languages_tests_and_never_sent_emails_are_left_out(check, tree):
    files = {
        "packages/i18n/src/locales/fr/new.json": '{"a": "https://plane.so"}',
        "apps/web/app/new.test.tsx": '"https://plane.so"',
        "apps/web/node_modules/x/index.js": '"https://plane.so"',
        "apps/api/templates/emails/old.html": "<p>Old</p>",
    }
    assert check(tree(files)) == []
