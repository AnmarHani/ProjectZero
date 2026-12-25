# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The step `script`: what a script can compute, and that it can do nothing else."""

import json
import os
import subprocess
import sys
import time

import pytest

from projectzero.auto.flow import sandbox, script
from projectzero.auto.registry import Bad
from projectzero.core.models import OrgSettings

pytestmark = [pytest.mark.unit, pytest.mark.feature("automations")]


def result(code, input=None):
    return script.script(None, {"code": code, "input": input})["result"]


def failure(code, input=None):
    with pytest.raises(Bad) as caught:
        result(code, input)
    return caught.value.code, getattr(caught.value, "text", "")


@pytest.mark.parametrize(
    "code, expected",
    [
        ("return {total: input.a + input.b, name: 'سارة'}", {"total": 3, "name": "سارة"}),
        ("let a = 1", None),
        ("return [NaN, undefined, 2]", [None, None, 2]),
        ("return input.list.filter(x => x > 1).map(String)", ["2", "3"]),
        ("return 1 // the end", 1),
        ("var input = 5; return input", 5),
    ],
)
def test_what_it_computes(code, expected):
    assert result(code, {"a": 1, "b": 2, "list": [1, 2, 3]}) == expected


def test_a_value_cannot_become_code():
    text = '"); throw 1; ("\\u2028</script>'
    assert result("return input", {"a": text}) == {"a": text}


@pytest.mark.parametrize(
    "code, expected, words",
    [
        ("const a = 1;\nthrow new Error('no ' + a)", "script_failed", "2: Error: no 1"),
        ("const a = 1;\nlet 1b", "script_failed", "2: SyntaxError"),
        ("return nothing.here", "script_failed", "1: ReferenceError"),
        ("function f() { return f() + 1 }\nreturn f()", "script_failed", ""),
        ("while (true) {}", "script_too_slow", ""),
        ("return /^(a+)+$/.test('a'.repeat(40) + 'b')", "script_too_slow", ""),
        ("let a = [];\nwhile (true) a.push('x'.repeat(100000) + a.length)", "script_too_big", ""),
        ("return 'x'.repeat(300000)", "value_too_large", ""),
    ],
)
def test_what_stops_it(code, expected, words):
    begun = time.monotonic()
    code, text = failure(code)
    assert code == expected and text.startswith(words) and time.monotonic() - begun < script.SECONDS


@pytest.mark.parametrize(
    "name", ["require", "process", "std", "os", "fetch", "XMLHttpRequest", "WebSocket", "Deno", "print"]
)
def test_there_is_nothing_to_reach_the_outside_with(name):
    assert result(f"return typeof {name}") == "undefined"


def test_no_script_leads_to_another():
    for code in ("return import('os')", "return eval('1 + 1')", "return new Function('return 2')()"):
        try:
            assert result(code) in (None, 2, {})
        except Bad as error:
            assert error.code == "script_failed"
    result("globalThis.kept = 1; Array.prototype.map = null")
    assert result("return [typeof kept, [1].map(x => x + 1)]") == ["undefined", [2]]


# What the process still could if a script broke out of the engine.

PROBE = """
import importlib.util, json, os, socket, sys
spec = importlib.util.spec_from_file_location("sandbox", sys.argv[1])
sandbox = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sandbox)
sandbox._give_up_rights()
def can(work):
    try:
        work()
    except (OSError, MemoryError):
        return False
    return True
told = {
    "read": can(lambda: open("/etc/passwd")),
    "write": can(lambda: open("/tmp/pz-script", "w")),
    "connect": can(lambda: socket.socket()),
    "start": can(lambda: os.fork() or os._exit(0)),
    "take": can(lambda: bytearray(300 * 1024 * 1024)),
    "root": os.getuid() == 0 or can(lambda: os.setuid(0)),
    "settings": sorted(set(os.environ) - {"LC_CTYPE"}),
}
sys.stdout.write(json.dumps(told))
"""


def test_the_process_has_given_up_its_rights():
    done = subprocess.run(
        [sys.executable, "-I", "-c", PROBE, sandbox.__file__], env={}, capture_output=True, text=True, timeout=30
    )
    told = json.loads(done.stdout or "{}")
    assert told == {
        "read": False,
        "write": False,
        "connect": False,
        "start": False,
        "take": False,
        "root": False,
        "settings": [],
    }, done.stderr


def test_the_process_does_not_get_the_settings_of_the_server(monkeypatch, tmp_path):
    spy = tmp_path / "spy.py"
    spy.write_text("import json, os\nprint(json.dumps({'result': json.dumps([*os.environ, os.getcwd()])}))")
    monkeypatch.setattr(sandbox, "__file__", str(spy))
    assert "SECRET_KEY" in os.environ and set(result("return 1")) <= {"LC_CTYPE", "/"}


def test_a_process_that_hangs_is_ended(monkeypatch, tmp_path):
    stuck = tmp_path / "stuck.py"
    stuck.write_text("import time\ntime.sleep(60)")
    monkeypatch.setattr(sandbox, "__file__", str(stuck))
    monkeypatch.setattr(script, "SECONDS", 0.5)
    begun = time.monotonic()
    assert failure("return 1")[0] == "script_too_slow" and time.monotonic() - begun < 5
    # None of them stays behind.
    with pytest.raises(ChildProcessError):
        os.waitpid(-1, os.WNOHANG)


@pytest.mark.django_db
def test_it_is_off_until_an_admin_allows_it(monkeypatch):
    assert script._not_available(None, None) == "not_allowed_here"
    OrgSettings.objects.update(automation_scripts=True)
    assert script._not_available(None, None) is None
    monkeypatch.setattr(script, "ENGINE", "no_such_engine")
    assert script._not_available(None, None) == "scripts_missing"
