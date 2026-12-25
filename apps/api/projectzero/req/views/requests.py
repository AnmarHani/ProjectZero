# SPDX-License-Identifier: AGPL-3.0-only

from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core import i18n
from projectzero.core.views import PzAPIView
from projectzero.org import people
from projectzero.req import detail, queues, route, service, visibility


class Change(serializers.Serializer):
    title = serializers.CharField(max_length=255, allow_blank=True, required=False)
    # By the ID of the field. `values.set` looks at them, so that it can say what is wrong with each.
    answers = serializers.DictField(required=False)
    # Whom it is for, if not for the caller.
    requester = serializers.PrimaryKeyRelatedField(queryset=people.active(), required=False)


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


def sent(request, user_id):
    """The answer to sending it: all steps with their approvers, and who has it now."""
    steps, department = route.steps_of(request)[request.pk], request.department
    if step := route.current(steps):
        after = {"kind": "approval", "step": step.number, "waiting_for": route.waiting_for(step)}
    else:
        name = i18n.name(department.name_en, department.name_ar, i18n.current_locale())
        after = {"kind": "queue", "department": name}
    return _answer(request, steps=route.shown(request, steps, user_id), next=after)


class RequestsView(PzAPIView):
    access_rule = "custom"

    def post(self, request):
        body = NewRequest(data=request.data)
        body.is_valid(raise_exception=True)
        wanted = body.validated_data
        return _answer(service.create_draft(request.user, wanted.pop("type"), **wanted), status=201)


class RequestView(PzAPIView):
    """By its ID or its number."""

    access_rule = "custom"

    def get(self, request, ref):
        user_id = request.user.id
        found = detail.find(user_id, ref)
        lent = visibility.lent(request.user, found)
        shown = detail.detail(found, user_id)
        shown["pz"]["emergency"] = lent and {"reason": lent.reason, "expires_at": lent.expires_at}
        return Response(shown)

    def patch(self, request, ref):
        found = detail.find(request.user.id, ref)
        body = Change(data=request.data)
        body.is_valid(raise_exception=True)
        return _answer(service.save_draft(request.user, found.pk, **body.validated_data))


class SubmitView(PzAPIView):
    access_rule = "custom"
    command = staticmethod(service.submit)

    def post(self, request, request_id):
        once = Once(data={"key": request.headers.get("Idempotency-Key")})
        once.is_valid(raise_exception=True)
        return sent(self.command(request.user, request_id, once.validated_data["key"]), request.user.id)


class AskAgainView(PzAPIView):
    access_rule = "custom"

    def post(self, request, request_id):
        return _answer(service.ask_again(request.user, request_id), status=201)


class CancelView(PzAPIView):
    access_rule = "custom"

    def post(self, request, request_id):
        return _answer(service.cancel(request.user, request_id))
