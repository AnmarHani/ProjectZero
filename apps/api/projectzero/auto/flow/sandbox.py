# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""The other side of `script`: a process of its own that runs one piece of JavaScript and ends.

QuickJS has no files, no network and no clock to wait on, so a script can only compute. In case it ever breaks out of
that, the process has given up what it could do harm with before it reads the script: it can open no file and no
connection, start nothing, and has neither the settings of the server nor its rights. It imports nothing of ours."""

import json
import os
import re
import resource
import sys

SECONDS = 2
MEMORY = 64 * 1024 * 1024
STACK = 512 * 1024
LARGEST = 256 * 1024
NOBODY = 65534


def _give_up_rights():
    if os.getuid() == 0:
        os.setgroups([])
        os.setgid(NOBODY)
        os.setuid(NOBODY)
    limits = {
        # Python and the engine itself need some of it besides what the script may have.
        resource.RLIMIT_AS: 4 * MEMORY,
        resource.RLIMIT_CPU: SECONDS + 1,
        resource.RLIMIT_FSIZE: 0,
        resource.RLIMIT_NPROC: 0,
        resource.RLIMIT_CORE: 0,
        resource.RLIMIT_NOFILE: 0,
    }
    for which, most in limits.items():
        resource.setrlimit(which, (most, most))


def _run(quickjs, code, given):
    """`{"result"}` or `{"error", "text"}`."""
    context = quickjs.Context()
    context.set_memory_limit(MEMORY)
    context.set_max_stack_size(STACK)
    context.set_time_limit(SECONDS)
    context.set("_given", given)
    try:
        # The script begins on line 1, as the person sees it.
        made = context.eval(f"JSON.stringify((function (input) {{ {code}\n}})(JSON.parse(_given)))")
    except quickjs.JSException as error:
        text, _, where = str(error).partition("\n")
        if "interrupted" in text:
            return {"error": "script_too_slow"}
        if "out of memory" in text:
            return {"error": "script_too_big"}
        line = re.search(r"<input>:(\d+)", where)
        return {"error": "script_failed", "text": f"{line[1]}: {text[:300]}" if line else text[:300]}
    except (UnicodeError, MemoryError):
        return {"error": "script_too_big"}
    if made is not None and len(made.encode()) > LARGEST:
        return {"error": "value_too_large"}
    return {"result": made}


def main():
    import quickjs

    told = json.loads(sys.stdin.buffer.read())
    _give_up_rights()
    sys.stdout.write(json.dumps(_run(quickjs, told["code"], told["input"])))


if __name__ == "__main__":
    main()
