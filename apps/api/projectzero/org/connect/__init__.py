# SPDX-License-Identifier: AGPL-3.0-only

"""How an AI agent gets access when its person signs in, instead of a token that somebody copies into it.

This is OAuth 2.1 as the Model Context Protocol asks for it. `finding` says where everything is, `programs` knows who
asks, `question` reads what a program wants from the page, and `giving` hands out codes and the secrets behind them.
What comes out is a `Token` like any other, with the same rights, list, log and end: see `projectzero.org.tokens`.
"""


class Wrong(Exception):
    """A refusal to a program, in the words of the standards. A person never reads it."""

    def __init__(self, error, description, status=400):
        super().__init__(description)
        self.error, self.description, self.status = error, description, status


def says_twice(given):
    """Whether a parameter stands there more than once. Only the resource may."""
    return any(name != "resource" and len(values) > 1 for name, values in given.lists())
