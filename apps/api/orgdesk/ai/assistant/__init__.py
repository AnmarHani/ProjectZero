# SPDX-License-Identifier: AGPL-3.0-only

"""The assistant: one sentence in, an event stream out. Nothing that is sent or received is stored or logged.

`ask` is the front door, and each kind of sentence registers there. No module here reads content, except `sight`, which
reads it as the person who asks.
"""
