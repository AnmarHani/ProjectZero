# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Run only template batches and imports of work items in the browser fixture's internal network."""

import os
import time

import django
from django.core.management import CommandError
from django.db import close_old_connections, connection
from django.test import override_settings

POLL_SECONDS = 2


def run(*, once=False):
    db = connection.settings_dict
    if os.getenv("PZ_E2E") != "1" or db["NAME"] != "projectzero_e2e" or db["HOST"] != "e2e-db":
        raise CommandError("Only the disposable projectzero-e2e stack may run this worker.")
    from projectzero.core import jobs
    from projectzero.core.job_models import Job
    from projectzero.items.imports import work
    from projectzero.proj.tpl import runs

    with override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"):
        while True:
            close_old_connections()
            if os.getenv("PZ_NO_MAIL") == "1":
                # The company in the pictures has no mail server, and an email that waits would be shown as a problem.
                Job.objects.filter(kind="core.email", state=Job.State.QUEUED).update(state=Job.State.DONE)
            count = jobs.run_local_batch((runs.JOB, work.JOB, work.UNDO), 1)
            if once:
                return
            if not count:
                time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    django.setup()
    run()
