# SPDX-License-Identifier: AGPL-3.0-only

"""What a program asks for when it opens the page: who it is, where to return, and what proves later that it asked."""

import re
from typing import NamedTuple
from urllib.parse import urlencode

from projectzero.core.errors import Invalid, Refused
from projectzero.org.connect import finding, programs, says_twice

_CHALLENGE = re.compile(r"[A-Za-z0-9_-]{43}")
LOCAL, UNPROVEN = "local", "unproven"


class Question(NamedTuple):
    program: programs.Program
    address: str
    state: str
    challenge: str

    @property
    def host(self):
        return programs.host_of(self.address)

    @property
    def doubt(self):
        """Why the name may be false: any program on the same computer can listen there, or nobody vouches for it."""
        if self.host in programs.LOCAL:
            return LOCAL
        return None if self.program.home == self.host else UNPROVEN

    def answer(self, **values):
        """The address of the program with our answer, and with who gave it (RFC 9207)."""
        values |= {"state": self.state} if self.state else {}
        values["iss"] = finding.issuer()
        return f"{self.address}{'&' if '?' in self.address else '?'}{urlencode(values)}"


def read(query):
    """The `Question` in the parameters of the page. A refusal has `back`, the way to tell the program, only when its
    address was one of its own. The person decides whether to go there."""
    if not finding.is_on():
        raise Refused("connect_off", message_key="connect.off")
    if says_twice(query):
        raise Invalid("connect_unclear", message_key="connect.unclear")
    program = programs.find(query.get("client_id", ""))
    address = query.get("redirect_uri", "")
    if not programs.returns_to(program, address):
        raise Invalid("connect_wrong_return", {"name": program.name}, message_key="connect.wrong_return")
    question = Question(program, address, query.get("state", ""), query.get("code_challenge", ""))
    if error := _error(question, query):
        details = {"name": program.name, "back": question.answer(error=error)}
        raise Invalid("connect_not_safe", details, message_key="connect.not_safe")
    return question


def _error(question, query):
    if query.get("response_type") != "code":
        return "unsupported_response_type"
    if query.get("code_challenge_method") != "S256" or not _CHALLENGE.fullmatch(question.challenge):
        return "invalid_request"
    if query.get("response_mode", "query") != "query":
        return "invalid_request"
    if not all(finding.is_ours(each) for each in query.getlist("resource")):
        return "invalid_target"
