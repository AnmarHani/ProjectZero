# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Only on the Python path of the synthetic load container, outside the deployed Django package."""

import os

if (
    os.environ.get("PZ_SYNTHETIC_LOAD") != "yes"
    or os.environ.get("DATABASE_URL")
    != "postgresql://load:load@test-db:5432/projectzero_load"
    or os.environ.get("REDIS_URL") != "redis://test-redis:6379/0"
    or os.environ.get("AMQP_URL") != "memory://"
):
    raise RuntimeError("These settings require the isolated load container.")

from projectzero.settings.test import *

DEBUG = False
ALLOWED_HOSTS = ["127.0.0.1"]
EMAIL_BACKEND = "django.core.mail.backends.dummy.EmailBackend"
