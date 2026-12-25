# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import plane_path
from projectzero.mcp.views import AgentsView
from projectzero.org.tokens.v1 import MCP

plane_urlpatterns = [plane_path(MCP, AgentsView.as_view(), "pz-mcp")]
