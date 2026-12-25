# SPDX-License-Identifier: AGPL-3.0-only

import importlib
import pkgutil

from django.apps import AppConfig

from projectzero.core.autoload import import_all


class PzAppConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"

    def import_models(self):
        """Django reads `models.py`; we also keep models in `<feature>_models.py`."""
        super().import_models()
        for info in pkgutil.iter_modules(self.module.__path__):
            if info.name.endswith("_models"):
                importlib.import_module(f"{self.name}.{info.name}")

    def ready(self):
        import_all(self.name)
