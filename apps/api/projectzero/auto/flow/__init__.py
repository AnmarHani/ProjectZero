# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Automations as a graph of steps.

`steps` is the registry, `graph` checks a flow, `values` reads `{{ }}`, `run` does the work and `flows` saves and
publishes. The modules `logic`, `tasks`, `people` and `triggers` hold the steps. Requests register theirs in
`req/flows.py`."""
