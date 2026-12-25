# SPDX-License-Identifier: AGPL-3.0-only

from celery import shared_task

from projectzero.org import projector


@shared_task
def reconcile():
    projector.reconcile()
