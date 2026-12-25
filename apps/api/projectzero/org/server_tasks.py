# SPDX-License-Identifier: AGPL-3.0-only

from celery import shared_task

from projectzero.org.server import releases


@shared_task
def check_releases():
    releases.queue()
