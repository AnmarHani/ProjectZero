# SPDX-License-Identifier: AGPL-3.0-only

import inspect

from projectzero.core import hooks
from plane.license.api.permissions import InstanceAdminPermission
from plane.license.api.views.instance import InstanceEndpoint

# What the sign-in page and the console's first page need. Plane also tells visitors the instance ID, the version,
# the list of allowed email addresses and who owns the installation.
PUBLIC = ("is_setup_done", "workspaces_exist")

# Plane keeps its answer for two hours, which would also keep what only an admin may see.
_uncached_get = inspect.unwrap(InstanceEndpoint.get)


class InstanceView(InstanceEndpoint):
    access_rule = "open"  # Plane's own check guards PATCH

    def get(self, request):
        response = _uncached_get(self, request)
        if "config" in response.data:
            response.data["config"]["has_llm_configured"] = hooks.call("ai_configured", default=False)
            if not InstanceAdminPermission().has_permission(request, self):
                instance = response.data["instance"]
                response.data["instance"] = {key: instance[key] for key in PUBLIC}
            # Not the same as `is_setup_done`: the console may have its account before anybody works here.
            response.data["instance"]["needs_setup"] = hooks.call("needs_setup", default=False)
        return response
