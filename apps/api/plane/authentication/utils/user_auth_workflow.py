# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

from django.apps import apps  # PROJECTZERO-PATCH(P2)

from .workspace_project_join import process_workspace_project_invitations


def post_user_auth_workflow(user, is_signup, request):
    # PROJECTZERO-PATCH(P2) begin
    if apps.is_installed("projectzero.org"):  # not in Plane's own tests
        from projectzero.org import invitations

        return invitations.on_sign_in(user, is_signup, request)
    # PROJECTZERO-PATCH(P2) end
    process_workspace_project_invitations(user=user)
