# SPDX-License-Identifier: AGPL-3.0-only

from django.http import HttpResponse
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import branding
from projectzero.core.errors import NotFound
from projectzero.core.permissions import ORG_CLIENTS_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.core.views_branding import ImageField
from projectzero.proj import clients
from projectzero.proj.client_models import MOST_CONTACTS, NAME_LENGTH, NOTES_LENGTH


class ContactInput(serializers.Serializer):
    name = serializers.CharField(max_length=NAME_LENGTH)
    role = serializers.CharField(max_length=NAME_LENGTH, allow_blank=True, default="")
    email = serializers.EmailField(max_length=254, allow_blank=True, default="")
    phone = serializers.RegexField(r"^[0-9+()./ -]*\Z", max_length=40, allow_blank=True, default="")
    note = serializers.CharField(max_length=500, allow_blank=True, default="")


class ClientInput(serializers.Serializer):
    name = serializers.CharField(max_length=NAME_LENGTH)
    notes = serializers.CharField(max_length=NOTES_LENGTH, allow_blank=True, default="", trim_whitespace=False)
    contacts = ContactInput(many=True, max_length=MOST_CONTACTS, default=list)


class LogoInput(serializers.Serializer):
    logo = ImageField()


class ProjectClients(serializers.Serializer):
    clients = serializers.ListField(child=serializers.UUIDField(), max_length=50)


def _client(request, client_id, status=200):
    user_id = request.user.id
    return Response(clients.detail(user_id, clients.find(user_id, client_id)), status=status)


class ClientsView(PzAPIView):
    """Those the caller may read. Only holders of `org.clients.manage` add one."""

    access_rule = "signed_in"
    write_rule = ORG_CLIENTS_MANAGE

    def get(self, request):
        archived = request.query_params.get("archived") == "1"
        return Response({"results": clients.listing(request.user.id, archived), "can": _can(request)})

    def post(self, request):
        body = ClientInput(data=request.data)
        body.is_valid(raise_exception=True)
        client = clients.create(request.user, **body.validated_data)
        return _client(request, client.id, status=201)


def _can(request):
    return ["manage"] if clients.manages(request.user.id) else []


class _OneClient(PzAPIView):
    """For whoever may not read it, it does not exist. Changing it needs `org.clients.manage`."""

    access_rule = "signed_in"

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        clients.find(request.user.id, kwargs["client_id"])


class ClientView(_OneClient):
    def get(self, request, client_id):
        return _client(request, client_id)

    def patch(self, request, client_id):
        """What is left out stays as it is."""
        body = ClientInput(data=request.data, partial=True)
        body.is_valid(raise_exception=True)
        clients.update(request.user, client_id, **body.validated_data)
        return _client(request, client_id)

    def delete(self, request, client_id):
        clients.delete(request.user, client_id)
        return Response(status=204)


class ArchiveView(_OneClient):
    command = None

    def post(self, request, client_id):
        self.command(request.user, client_id)
        return _client(request, client_id)


class LogoView(_OneClient):
    def get(self, request, client_id):
        asset = clients.find(request.user.id, client_id).logo
        if asset is None:
            raise NotFound()
        content_type = asset.attributes["type"]
        if content_type == branding.SVG:
            content_type += "; charset=utf-8"
        # Nothing in it runs, also when somebody opens the address itself.
        headers = {
            "Content-Security-Policy": "sandbox",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=3600",
        }
        return HttpResponse(branding.read_file(asset), content_type=content_type, headers=headers)

    def put(self, request, client_id):
        """A form with the file as `logo`."""
        body = LogoInput(data=request.data)
        body.is_valid(raise_exception=True)
        clients.set_logo(request.user, client_id, body.validated_data["logo"])
        return _client(request, client_id)

    def delete(self, request, client_id):
        clients.set_logo(request.user, client_id, None)
        return _client(request, client_id)


class ChoicesView(PzAPIView):
    """What a project's clients are chosen from."""

    access_rule = "signed_in"

    def get(self, request):
        return Response({"results": clients.choices(request.user.id)})


class OneProjectView(PzAPIView):
    """For whoever may not open the project, it does not exist, whatever they send."""

    access_rule = "custom"

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if not clients.open_projects(request.user.id).filter(id=kwargs["project_id"]).exists():
            raise NotFound()


class ProjectClientsView(OneProjectView):
    def get(self, request, project_id):
        return Response(clients.of_project(request.user.id, project_id))

    def put(self, request, project_id):
        body = ProjectClients(data=request.data)
        body.is_valid(raise_exception=True)
        clients.set_for_project(request.user, project_id, body.validated_data["clients"])
        return Response(clients.of_project(request.user.id, project_id))
