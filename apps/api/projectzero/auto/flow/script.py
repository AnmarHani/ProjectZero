# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""A step written in JavaScript. It takes data and gives data. `sandbox` runs it."""

import json
import subprocess
import sys
from importlib.util import find_spec
from threading import Timer

from projectzero.auto.flow import sandbox, steps, values
from projectzero.auto.flow.steps import Failed, Field
from projectzero.core.models import OrgSettings

# The script itself ends sooner. This is for a process that does not.
SECONDS = 10
ENGINE = "quickjs"


def _not_available(user_id, place):
    if not OrgSettings.get().automation_scripts:
        return "not_allowed_here"
    return None if find_spec(ENGINE) else "scripts_missing"


@steps.register(
    "script",
    "logic",
    icon="code",
    available=_not_available,
    fields=(
        Field("code", "code", required=True, most=20000),
        Field("input", "json", templated=True),
    ),
    sample={"result": {"total": 3}},
)
def script(ctx, params):
    told = _answer({"code": params["code"], "input": json.dumps(params["input"])})
    if told.get("error"):
        raise Failed(told["error"], told.get("text", ""))
    return {"result": values.read_json(told["result"]) if told["result"] is not None else None}


def _answer(asked):
    process = subprocess.Popen(
        [sys.executable, "-I", sandbox.__file__],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        # Nothing of the server: its settings hold passwords.
        env={},
        cwd="/",
    )
    clock = Timer(SECONDS, process.kill)
    clock.start()
    try:
        try:
            process.stdin.write(json.dumps(asked).encode())
            process.stdin.close()
        except BrokenPipeError:
            pass
        # Never more than it may answer, whatever comes.
        text = process.stdout.read(2 * sandbox.LARGEST + 1024)
        return json.loads(text)
    except ValueError:
        # Its own limits, or the clock, ended it before it could answer.
        raise Failed("script_too_slow") from None
    finally:
        clock.cancel()
        process.kill()
        process.stdout.close()
        process.wait()
