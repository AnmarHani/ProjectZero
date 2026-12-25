# SPDX-License-Identifier: AGPL-3.0-only

"""Where a program finds the sign-in, the page on which a person decides, and what the program does afterwards."""

from ipaddress import ip_address, ip_network

from django.http import QueryDict
from rest_framework import exceptions
from rest_framework.authentication import SessionAuthentication
from rest_framework.parsers import FormParser, JSONParser
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle

from projectzero.core.errors import NotFound, PzError
from projectzero.core.views import PzAPIView
from projectzero.org.connect import Wrong, finding, giving, programs, question, says_twice
from projectzero.org.views.tokens import NewToken


class Programs(AnonRateThrottle):
    """Everybody whose programs run in the same place on the internet shares an address."""

    scope = "pz_connect"
    rate = "240/minute"

    def get_ident(self, request):
        """Whoever has one IPv6 address has the whole network of it, so that counts as one."""
        ident = super().get_ident(request)
        try:
            address = ip_address(ident)
        except ValueError:
            return ident
        address = getattr(address, "ipv4_mapped", None) or address
        return str(address if address.version == 4 else ip_network((address, 64), strict=False))


class Registering(Programs):
    scope = "pz_connect_register"
    rate = "20/hour"


class Asking(UserRateThrottle):
    """Opening the page can make this server read an address that somebody else chose."""

    scope = "pz_connect_page"
    rate = "30/minute"


class Choice(NewToken):
    name = None  # the program has one


class ConnectView(PzAPIView):
    """The page. Its own address has the parameters of the program, and both methods get them unchanged."""

    access_rule = "signed_in"
    # Unlike elsewhere the CSRF token of the session is asked for: one click here gives access to everything.
    authentication_classes = [SessionAuthentication]
    throttle_classes = [Asking]

    def throttled(self, request, wait):
        raise PzError("too_many", 429, message_key="connect.too_many")

    def get(self, request):
        asked = question.read(request.query_params)
        return Response(
            {
                "name": asked.program.name,
                "host": asked.host,
                "home": asked.program.home,
                "doubt": asked.doubt,
                "back": asked.answer(error="access_denied"),
            },
            headers={"Cache-Control": "no-store"},
        )

    def post(self, request):
        """Allow it. The answer says where to send the person."""
        asked = question.read(request.query_params)
        body = Choice(data=request.data)
        body.is_valid(raise_exception=True)
        return Response(
            {"to": giving.allow(request.user, asked, **body.validated_data)}, headers={"Cache-Control": "no-store"}
        )


class FindingView(PzAPIView):
    access_rule = "open"
    authentication_classes = []

    def get(self, request):
        if not finding.is_on():
            raise NotFound()
        path = request.path_info
        if path == finding.OF_SERVER:
            return Response(finding.server())
        return Response(finding.resource(path.removeprefix(finding.OF_RESOURCE) or finding.RESOURCE))


class ForPrograms(PzAPIView):
    """What a program calls without a session. Refusals have the form of the standards."""

    access_rule = "open"
    authentication_classes = []
    parser_classes = [FormParser]
    throttle_classes = [Programs]
    malformed = "invalid_request"

    def handle_exception(self, exc):
        if isinstance(exc, (exceptions.ParseError, exceptions.UnsupportedMediaType, RecursionError)):
            exc = Wrong(self.malformed, f"Send {self.parser_classes[0].media_type}.")
        if isinstance(exc, Wrong):
            return Response({"error": exc.error, "error_description": exc.description}, status=exc.status)
        return super().handle_exception(exc)

    @property
    def form(self):
        """What was sent. A body that is empty is an empty dict, whatever it was meant to be."""
        return self.request.data or QueryDict()

    def throttled(self, request, wait):
        raise PzError("too_many", 429, message_key="connect.too_many")

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "no-store"
        return response


class GiveView(ForPrograms):
    def post(self, request):
        form = self.form
        if says_twice(form):
            raise Wrong("invalid_request", "A parameter stands there twice.")
        match form.get("grant_type"):
            case "authorization_code":
                return Response(giving.exchange(form))
            case "refresh_token":
                return Response(giving.renew(form))
            case None:
                raise Wrong("invalid_request", "grant_type is missing.")
        raise Wrong("unsupported_grant_type", "Use authorization_code or refresh_token.")


class EndView(ForPrograms):
    def post(self, request):
        giving.end(self.form)
        return Response(status=200)


class RegisterView(ForPrograms):
    parser_classes = [JSONParser]
    throttle_classes = [Registering]
    malformed = "invalid_client_metadata"

    def post(self, request):
        if not finding.is_on():
            raise NotFound()
        program = programs.register(request.data)
        return Response(
            {
                "client_id": str(program.id),
                "client_id_issued_at": int(program.created_at.timestamp()),
                "client_name": program.name,
                "redirect_uris": program.returns,
                "grant_types": ["authorization_code", "refresh_token"],
                "response_types": ["code"],
                "token_endpoint_auth_method": "none",
            },
            status=201,
        )
