# SPDX-License-Identifier: AGPL-3.0-only

from django.db.models import Prefetch, Q
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.i18n import current_locale
from projectzero.core.models import OrgSettings
from projectzero.core.permissions import DEPARTMENT, ORG_TOKENS_MANAGE, PROJECT
from projectzero.core.place import given
from projectzero.core.views import PzAPIView
from projectzero.org.log_names import names_for
from projectzero.org.models import Token, TokenSecret
from projectzero.org.tokens import service
from projectzero.org.tokens.areas import AREAS, LEVELS, READ_ONLY, shown
from projectzero.org.tokens.service import IN_A_DAY, NOW
from plane.utils.paginator import BasePaginator


class Areas(serializers.DictField):
    child = serializers.ChoiceField(LEVELS)

    def to_internal_value(self, data):
        areas = super().to_internal_value(data)
        for area, level in areas.items():
            if area not in AREAS or area in READ_ONLY and level != LEVELS[0]:
                raise serializers.ValidationError("There is no such area", code="invalid_choice")
        return areas


class TokenPlace(serializers.Field):
    def to_internal_value(self, data):
        place = given(data)
        if place.keys() - {PROJECT, DEPARTMENT}:
            raise serializers.ValidationError("Name projects and departments", code="invalid_choice")
        return place


class TokenBody(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    areas = Areas(allow_empty=False)
    # Null for everything that the person has. It is asked for, so that nobody gives everything by leaving it out.
    places = serializers.ListField(child=TokenPlace(), allow_null=True, max_length=200)


class NewToken(TokenBody):
    expires_at = serializers.DateTimeField(allow_null=True)


class Rotation(serializers.Serializer):
    old_secret_ends = serializers.ChoiceField((NOW, IN_A_DAY))
    expires_at = serializers.DateTimeField(allow_null=True)


class TokenSettings(serializers.Serializer):
    personal_tokens = serializers.BooleanField()
    longest_days = serializers.IntegerField(min_value=1, max_value=3650, allow_null=True)
    # Left out, it stays as it is.
    agent_sign_in = serializers.BooleanField(required=False)
    confirm = serializers.BooleanField(default=False)


def shapes(tokens, viewer):
    """What may be shown of tokens. A place whose name the viewer may not know has the label None."""
    wanted = {pair for token in tokens for place in token.places or () for pair in place.items()}
    names = names_for(viewer.id, wanted, current_locale()) if wanted else {}
    settings = OrgSettings.get()
    return [_shape(token, names, settings) for token in tokens]


def _shape(token, names, settings):
    return {
        "id": token.id,
        "name": token.name,
        "person": {"id": token.account_id, "display_name": token.account.display_name},
        "service_account": token.account.is_bot,
        # Who was let in by signing in, and the host it returned to. None for a token that somebody made.
        "program": token.program and {key: token.program[key] for key in ("name", "host")},
        "areas": token.areas,
        "places": token.places
        and [
            {"kind": kind, "id": id, "label": names.get((kind, id))}
            for place in token.places
            for kind, id in place.items()
        ],
        "made_at": token.created_at,
        "expires_at": token.expires_at,
        "last_used_at": token.last_used_at,
        "state": service.state_of(token, settings),
        "secrets": [
            {"last_four": row.last_four, "made_at": row.created_at, "ends_at": row.ends_at}
            for row in token.secrets.all()
        ],
    }


def known():
    """With the secrets that still work, the newest first. Those of a connection mean nothing to anybody."""
    works = Q(ends_at=None) | Q(ends_at__gt=timezone.now())
    secrets = TokenSecret.objects.filter(works, token__program__isnull=True).order_by("-created_at")
    rows = Token.objects.filter(revoked_at=None).select_related("account")
    return rows.prefetch_related(Prefetch("secrets", secrets))


class TokenWork(PzAPIView):
    """What the addresses of a person's own tokens and of a service account's have in common."""

    access_rule = "self"

    def _body(self, serializer, **kwargs):
        body = serializer(data=self.request.data, **kwargs)
        body.is_valid(raise_exception=True)
        return body.validated_data

    def _shown(self, token):
        [shape] = shapes([known().get(id=token.id)], self.request.user)
        return shape

    def _with_secret(self, token, secret, status):
        return Response(self._shown(token) | {"secret": secret}, status=status, headers={"Cache-Control": "no-store"})


class MyTokensView(TokenWork):
    """The caller's own tokens. The secret stands in the answer that makes it and nowhere else."""

    def get(self, request):
        rows = known().filter(account=request.user).order_by("-created_at")
        return Response({"results": shapes(rows, request.user)})

    def post(self, request):
        return self._with_secret(*service.make(request.user, **self._body(NewToken)), status=201)


class MyTokenView(TokenWork):
    def patch(self, request, token_id):
        """The name, the areas and the places. A new end needs a new secret."""
        return Response(self._shown(service.change(request.user, token_id, self._body(TokenBody, partial=True))))

    def delete(self, request, token_id):
        """Revoke it, and say what it has set up that goes on."""
        _, goes_on = service.revoke(request.user, token_id)
        return Response({"goes_on": goes_on})


class RotateTokenView(TokenWork):
    def post(self, request, token_id):
        body = self._body(Rotation)
        found = service.rotate(request.user, token_id, old_ends=body["old_secret_ends"], expires_at=body["expires_at"])
        return self._with_secret(*found, status=200)


class TokenAreasView(PzAPIView):
    access_rule = "signed_in"

    def get(self, request):
        return Response({"results": shown(current_locale())})


class TokensView(BasePaginator, PzAPIView):
    """Every token of the organization, without anything that would open one."""

    access_rule = ORG_TOKENS_MANAGE

    def get(self, request):
        rows = known()
        if search := request.query_params.get("search", "").strip():
            rows = rows.filter(Q(name__icontains=search) | Q(account__display_name__icontains=search))
        return self.paginate(
            request,
            queryset=rows.order_by("-created_at", "id"),
            on_results=lambda tokens: shapes(tokens, request.user),
            default_per_page=50,
            max_per_page=100,
        )


class TokenView(PzAPIView):
    access_rule = ORG_TOKENS_MANAGE

    def delete(self, request, token_id):
        service.revoke_any(request.user, token_id)
        return Response(status=204)


class TokenSettingsView(PzAPIView):
    """Everybody may know what is allowed, because it is about tokens of their own."""

    access_rule = "signed_in"
    write_rule = ORG_TOKENS_MANAGE

    def get(self, request):
        return self._answer(OrgSettings.get())

    def put(self, request):
        """Without `confirm`, what would pause, shorten or end tokens is refused with how many there are."""
        body = TokenSettings(data=request.data)
        body.is_valid(raise_exception=True)
        wanted = body.validated_data
        return self._answer(
            service.save_settings(
                request.user,
                on=wanted["personal_tokens"],
                days=wanted["longest_days"],
                agents=wanted.get("agent_sign_in"),
                confirm=wanted["confirm"],
            )
        )

    def _answer(self, settings):
        return Response(
            {
                "personal_tokens": settings.personal_tokens,
                "longest_days": settings.personal_token_days,
                "agent_sign_in": settings.agent_sign_in,
            }
        )
