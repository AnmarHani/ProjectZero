# SPDX-License-Identifier: AGPL-3.0-only

"""What a server installs: its settings files stay whole, and versions are what they say."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = [pytest.mark.unit]

REPO = Path(os.environ.get("PROJECTZERO_REPO") or Path(__file__).resolve().parents[5])
SERVER = REPO / "deployments/projectzero"


def shell(code, *given, **more):
    """The functions of the command, one after the other, in a folder of their own."""
    parts = "".join(f". '{SERVER}/lib/{name}.sh'; " for name in ("settings", "server", "releases"))
    return subprocess.run(["sh", "-euc", parts + code, "sh", *given], capture_output=True, text=True, **more)


@pytest.mark.parametrize(
    "line, value",
    [
        ("NAME=plain", "plain"),
        ('NAME="with a space"', "with a space"),
        ("NAME='a # in it' # and a remark", "a # in it"),
        ("NAME=plain # and a remark", "plain"),
        ("NAME=first\nNAME=last", "last"),
        ("OTHER_NAME=other", ""),
        ("NAME=", ""),
    ],
)
def test_a_setting_is_read_as_docker_reads_it(tmp_path, line, value):
    (tmp_path / ".env").write_text(line + "\n")
    assert shell("value_of .env NAME", cwd=tmp_path).stdout == value + "\n"


def test_writing_a_setting_changes_only_its_line(tmp_path):
    file = tmp_path / ".env"
    file.write_text("# NAME=remark\nNAME=old\nOTHER_NAME=other\nNAME=older\n")
    file.chmod(0o600)
    value = "a & b/c 100% #1 'so'"
    assert shell('set_in .env NAME "$1"', value, cwd=tmp_path).returncode == 0
    assert file.read_text() == f'# NAME=remark\nNAME="{value}"\nOTHER_NAME=other\n'
    assert file.stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize("value", ['a"\nSECRET_KEY="mine', "$HOME", "`id`", "a\nb", "a\\"])
def test_a_value_that_would_mean_something_else_is_refused(tmp_path, value):
    (tmp_path / ".env").write_text("NAME=old\n")
    assert shell('set_in .env NAME "$1"', value, cwd=tmp_path).returncode != 0
    assert (tmp_path / ".env").read_text() == "NAME=old\n"


@pytest.mark.parametrize(
    "one, other, is_newer",
    [
        ("1.0.1", "1.0.0", 1),
        ("1.10.0", "1.9.9", 1),
        ("2.0.0", "1.99.99", 1),
        ("1.0.0", "1.0.0", 0),
        ("1.9.0", "1.10.0", 0),
    ],
)
def test_versions_are_compared_as_numbers(one, other, is_newer):
    assert (shell('newer "$1" "$2"', one, other).returncode == 0) is bool(is_newer)


@pytest.mark.parametrize("text", ["1.0", "v1.0.0", "1.0.0-rc1", "1.0.0\n2.0.0", "../1.0.0", "1.0.0;id", "", "1.0.0 "])
def test_a_version_is_three_numbers(text):
    assert shell('is_version "$1"', text).returncode != 0


# "update" as it is, on a server that only writes down what it is told. The new version never gets healthy.
FAILED_UPDATE = """
here=$SERVER home=$PWD state=state/update.json version=1.0.0 yes=1
files=releases/1.0.0/docker-compose.yml folder=releases/1.0.0
dc() { echo "$*" >> asked; }
project() { echo test; }
docker() { :; }
migrations() { read -r known < known; sed -i 1d known; echo "$known"; }
for each in take_lock work_folder check_update get_images let_queue_run_empty remove_old_releases; do
  eval "$each() { :; }"
done
choose_version() { found=1.1.0; }
save_before_update() { job_backup=2026-12-25_120000; }
wait_until_healthy() { unwell="it is broken"; [ -z "$1" ]; }
update 1.1.0
"""


@pytest.mark.parametrize(
    "before, after, restored",
    [("9 9", "10 10", True), ("9 9", "9 9", False), ("", "10 10", True), ("", "", True), ("9 9", "", True)],
)
def test_an_update_that_fails_brings_the_backup_back_unless_the_database_is_surely_the_same(
    tmp_path, before, after, restored
):
    for version in ("1.0.0", "1.1.0"):
        (tmp_path / "releases" / version).mkdir(parents=True)
        (tmp_path / "releases" / version / "docker-compose.yml").touch()
    (tmp_path / "state").mkdir()
    (tmp_path / ".env").write_text('COMPOSE_FILE="releases/1.0.0/docker-compose.yml"\n')
    (tmp_path / "known").write_text(f"{before}\n{after}\n")
    code = f". '{SERVER}/lib/update.sh'; SERVER='{SERVER}'; {FAILED_UPDATE}"
    done = shell(code, cwd=tmp_path)
    assert done.returncode == 1 and "Version 1.0.0 runs again" in done.stdout, done.stdout + done.stderr
    asked = (tmp_path / "asked").read_text()
    assert ("restore-inside.sh 2026-12-25_120000 --replace" in asked) is restored
    assert ("with the data from before the update" in done.stdout) is restored
    assert "releases/1.0.0/" in (tmp_path / ".env").read_text()


# "get_images" as it is, where Docker has every image already, so that nothing is refused only because it is missing.
GET_IMAGES = """
here=$SERVER images=registry.example.com/desk work=$PWD log_file=$PWD/log
dc() { echo "$ASKED"; }
sign_in_to_registry() { :; }
value_of() { :; }
docker() { echo "$*" >> asked; }
get_images 1.1.0
"""
WHOLE = "ghcr.io/anmarhani/projectzero-web@sha256:" + "a" * 64


@pytest.mark.parametrize(
    "asked, released, refusal",
    [
        ("projectzero-web:1.1.0", WHOLE, None),
        ("projectzero-web:1.1.0", WHOLE.replace("ghcr.io", "evil.example.com"), "does not say which image"),
        ("projectzero-web:1.1.0", WHOLE.replace("-web@", "-api@"), "does not say which image"),
        ("projectzero-web:1.1.0", WHOLE.replace("@sha256:" + "a" * 64, ":1.1.0"), "does not say which image"),
        ("projectzero-web:1.0.0", WHOLE, "image of another version"),
        ("projectzero-web", WHOLE, "image of another version"),
    ],
)
def test_our_images_are_only_taken_by_the_checksum_of_the_release(tmp_path, asked, released, refusal):
    (tmp_path / "releases/1.1.0").mkdir(parents=True)
    (tmp_path / "releases/1.1.0/release.json").write_text(json.dumps({"images": {"web": released}}))
    code = f"SERVER='{SERVER}'; ASKED='registry.example.com/desk/{asked}'; {GET_IMAGES}"
    done = shell(code, cwd=tmp_path)
    told = (tmp_path / "asked").read_text() if (tmp_path / "asked").exists() else ""
    if refusal:
        assert done.returncode == 1 and refusal in done.stdout and not told, done.stdout + done.stderr + told
    else:
        assert done.returncode == 0, done.stdout + done.stderr
        assert "pull registry.example.com/desk/projectzero-web@sha256:" + "a" * 64 in told


def test_every_setting_is_explained_and_the_version_is_the_same_everywhere():
    for script in ("scripts/projectzero/make_settings.py", "deployments/projectzero/release/version.py"):
        done = subprocess.run([sys.executable, str(REPO / script), "--check"], capture_output=True, text=True)
        assert done.returncode == 0, done.stdout + done.stderr
