# SPDX-License-Identifier: AGPL-3.0-only

import importlib
import pkgutil

SKIPPED = {"migrations", "tests"}


def import_all(package_name):
    """Import every module of a package, so that anything registered by decorator is registered.

    Returns the modules in name order.
    """
    package = importlib.import_module(package_name)
    modules = []
    for info in sorted(pkgutil.iter_modules(package.__path__), key=lambda info: info.name):
        if info.name in SKIPPED:
            continue
        name = f"{package_name}.{info.name}"
        modules.append(importlib.import_module(name))
        if info.ispkg:
            modules.extend(import_all(name))
    return modules
