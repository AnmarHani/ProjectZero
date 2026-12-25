# SPDX-License-Identifier: AGPL-3.0-only

from projectzero.core.routing import pz_path
from projectzero.ins.views_example import ExampleView

pz_urlpatterns = [
    pz_path("setup/example/", ExampleView.as_view(), "setup-example"),
]
