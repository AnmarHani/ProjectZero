# SPDX-License-Identifier: AGPL-3.0-only

"""The only way to change a request. Each command takes the person, finds the request among those they may open, and
keeps its row locked until the change is saved."""

from orgdesk.req.service.base import locked, set_status
from orgdesk.req.service.drafts import create_draft, save_draft
from orgdesk.req.service.submit import cancel, submit

__all__ = ["cancel", "create_draft", "locked", "save_draft", "set_status", "submit"]
