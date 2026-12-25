# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Editable fields on a request in work. The submitted form belongs to its requester."""

from projectzero.core.errors import Refused
from projectzero.core.permissions import DEPARTMENT
from projectzero.items import field_access, fields, item_values, values
from projectzero.items.field_models import Field
from projectzero.req.content import issue
from projectzero.req.service import lifecycle
from projectzero.req.service.base import locked


def editable(user_id, field):
    """The caller must have selected this field from visible_fields for the request's department."""
    return (
        field.scope_type in (Field.Scope.DEPARTMENT, Field.Scope.ORGANIZATION)
        and field.type not in (*fields.COMPUTED, "file", "files", "relation")
        and field_access._is_open(user_id, field, "can_edit")
    )


def write(user, request_id, field_id, value):
    # item_values.write accepts project items only. Keep the request lock and use the same value validation.
    with locked(request_id, user.id) as request:
        if not lifecycle.may_work(request, user.id):
            raise Refused()
        lifecycle._check_in_work(request)
        field = field_access.visible_fields(user.id, {DEPARTMENT: request.department_id}).get(field_id)
        if not field or not editable(user.id, field):
            raise Refused()
        values.set(request_id, {field_id: value}, [item_values._question(field)], check_required=True)
        issue.log(request, user, "customproperty_" + field_id, None, None)
    return request
