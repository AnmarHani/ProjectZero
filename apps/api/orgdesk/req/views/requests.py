# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from orgdesk.core import i18n
from orgdesk.core.views import OdAPIView
from orgdesk.req import detail, queues, route, service


class Change(serializers.Serializer):
    title = serializers.CharField(max_length=255, allow_blank=True, required=False)
    # By the ID of the field. `values.set` looks at them, so that it can say what is wrong with each.
    answers = serializers.DictField(required=False)


class NewRequest(Change):
    type = serializers.UUIDField()


class Once(serializers.Serializer):
    key = serializers.CharField(max_length=64, allow_null=True)


def _answer(request, status=200, **more):
    locale, shown = i18n.current_locale(), request.status
    return Response(
        {
            "id": request.pk,
            "number": queues.number(request.issue),
            "status": {"standard": shown.standard, "label": i18n.label(shown.name_en, shown.name_ar, locale)},
            **more,
        },
        status=status,
    )


def sent(request):
    """The answer to sending it: all steps with their approvers, and who has it now."""
    steps, department = route.steps_of(request)[request.pk], request.department
    if step := route.current(steps):
        after = {"kind": "approval", "step": step.number, "waiting_for": route.waiting_for(step)}
    else:
        name = i18n.name(department.name_en, department.name_ar, i18n.current_locale())
        after = {"kind": "queue", "department": name}
    return _answer(request, steps=route.shown(request, steps), next=after)


class RequestsView(OdAPIView):
    access_rule = "custom"

    def post(self, request):
        body = NewRequest(data=request.data)
        body.is_valid(raise_exception=True)
        wanted = body.validated_data
        return _answer(service.create_draft(request.user, wanted.pop("type"), **wanted), status=201)


class RequestView(OdAPIView):
    """By its ID or its number."""

    access_rule = "custom"

    def get(self, request, ref):
        user_id = request.user.id
        return Response(detail.detail(detail.find(user_id, ref), user_id))

    def patch(self, request, ref):
        found = detail.find(request.user.id, ref)
        body = Change(data=request.data)
        body.is_valid(raise_exception=True)
        return _answer(service.save_draft(request.user, found.pk, **body.validated_data))


class SubmitView(OdAPIView):
    access_rule = "custom"
    command = staticmethod(service.submit)

    def post(self, request, request_id):
        once = Once(data={"key": request.headers.get("Idempotency-Key")})
        once.is_valid(raise_exception=True)
        return sent(self.command(request.user, request_id, once.validated_data["key"]))


class CancelView(OdAPIView):
    access_rule = "custom"

    def post(self, request, request_id):
        return _answer(service.cancel(request.user, request_id))
