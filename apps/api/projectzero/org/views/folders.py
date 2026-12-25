# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.i18n import current_locale
from projectzero.core.views import PzAPIView
from projectzero.org import changes, placement
from projectzero.org.models import Folder
from projectzero.org.views.names import Name


class FolderRow(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    name = Name()


def _names(request):
    body = FolderRow(data=request.data)
    body.is_valid(raise_exception=True)
    return body.validated_data


def _answer(folder_id, status=200):
    return Response(FolderRow(Folder.objects.labelled(current_locale()).get(id=folder_id)).data, status=status)


class FoldersView(PzAPIView):
    access_rule = "custom"

    def post(self, request, department_id=None):
        names = _names(request)
        with changes.change(request.user) as ch:
            folder = placement.create_folder(ch, department_id, **names)
        return _answer(folder.id, status=201)


class FolderView(PzAPIView):
    access_rule = "custom"

    def get(self, request, folder_id):
        """Both names, to change them. The tree has the one that the reader sees."""
        placement.check_folder(request.user.id, "rename", folder_id)
        return _answer(folder_id)

    def patch(self, request, folder_id):
        names = _names(request)
        with changes.change(request.user) as ch:
            placement.rename_folder(ch, folder_id, **names)
        return _answer(folder_id)

    def delete(self, request, folder_id):
        with changes.change(request.user) as ch:
            placement.delete_folder(ch, folder_id)
        return Response(status=204)
