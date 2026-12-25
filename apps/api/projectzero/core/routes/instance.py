# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.instance_view import InstanceView
from projectzero.core.routing import plane_path

plane_urlpatterns = [plane_path("api/instances/", InstanceView.as_view(), "instance", returns_data=True)]
