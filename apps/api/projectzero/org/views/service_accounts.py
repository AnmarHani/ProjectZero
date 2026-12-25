# SPDX-License-Identifier: AGPL-3.0-only

from django.db.models import Count, Max, Q
from rest_framework import serializers
from rest_framework.response import Response

from projectzero.core.i18n import current_locale
from projectzero.core.permissions import ORG_SERVICE_ACCOUNTS_MANAGE
from projectzero.core.views import PzAPIView
from projectzero.core.views_branding import ImageField
from projectzero.org import changes, grants, people, service_accounts
from projectzero.org.access import limits, places, reach
from projectzero.org.models import Grant, Token
from projectzero.org.views.grants import GrantedBy, Reason
from projectzero.org.views.roles import RoleName
from projectzero.org.views.tokens import NewToken, Rotation, TokenBody, TokenWork, known, shapes


class AccountBody(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    purpose = serializers.CharField(max_length=500)
    responsible = serializers.PrimaryKeyRelatedField(queryset=people.active())


class AccountChange(AccountBody, Reason):
    """With a reason for another responsible person, who gets to read what it has sent."""


# With a reason from whoever gets to what the account has sent or owns without looking after it.
class NewAccountToken(NewToken, Reason):
    pass


class AccountToken(TokenBody, Reason):
    pass


class AccountRotation(Rotation, Reason):
    pass


class PictureInput(serializers.Serializer):
    picture = ImageField()


def _person(user):
    return user and {"id": user.id, "display_name": user.display_name, "is_active": user.is_active}


def _shapes(accounts):
    accounts = list(accounts)
    rows = Token.objects.not_over().filter(account__in=[account.user_id for account in accounts]).values("account")
    counts = {row["account"]: row["count"] for row in rows.annotate(count=Count("id"))}
    # With the tokens that are over, because they were used too.
    rows = Token.objects.filter(account__in=[account.user_id for account in accounts]).values("account")
    used = {row["account"]: row["last"] for row in rows.annotate(last=Max("last_used_at"))}
    return [
        {
            "id": account.user_id,
            "name": account.user.display_name,
            "purpose": account.purpose,
            "picture": account.user.avatar_url,
            "responsible": _person(account.responsible),
            "state": "active" if account.user.is_active else "paused",
            "made_at": account.created_at,
            "made_by": _person(account.made_by),
            "tokens": counts.get(account.user_id, 0),
            "last_used_at": used.get(account.user_id),
        }
        for account in accounts
    ]


def _access(viewer, account_id):
    """Its roles. A place whose name the viewer may not know has the label None."""
    found = list(grants.with_names(Grant.objects.filter(audience__entries__user=account_id, revoked_at=None)))
    names = reach.known(reach.reach(viewer.id), [places.key(grant.place) for grant in found], current_locale())
    rows = []
    for grant in found:
        kind, id = places.key(grant.place)
        rows.append(
            {
                "id": grant.id,
                "role": RoleName(grant.role).data,
                "place": {"kind": kind, "id": None if id is True else id, "label": names.get((kind, id))},
                "can_change": limits.may_decide(viewer.id, grant.place),
                "by": grant.created_by and GrantedBy(grant.created_by).data,
                "since": grant.created_at,
            }
        )
    return rows


class _Accounts(PzAPIView):
    access_rule = ORG_SERVICE_ACCOUNTS_MANAGE

    def _body(self, serializer, **kwargs):
        body = serializer(data=self.request.data, **kwargs)
        body.is_valid(raise_exception=True)
        return body.validated_data

    def _answer(self, account_id, status=200, **more):
        [shape] = _shapes([service_accounts.find(account_id)])
        return Response(shape | {"access": _access(self.request.user, account_id)} | more, status=status)


class ServiceAccountsView(_Accounts):
    def get(self, request):
        rows = service_accounts.known().order_by("user__display_name", "user")
        if search := request.query_params.get("search", "").strip():
            rows = rows.filter(Q(user__display_name__icontains=search) | Q(purpose__icontains=search))
        return Response({"results": _shapes(rows)})

    def post(self, request):
        with changes.change(request.user) as ch:
            account = service_accounts.make(ch, **self._body(AccountBody))
        return self._answer(account.user_id, status=201)


class ServiceAccountView(_Accounts):
    def get(self, request, account_id):
        return self._answer(account_id)

    def patch(self, request, account_id):
        wanted = self._body(AccountChange, partial=True)
        with changes.change(request.user, wanted.pop("reason", None)) as ch:
            service_accounts.change(ch, account_id, wanted)
        return self._answer(account_id)

    def delete(self, request, account_id):
        with changes.change(request.user) as ch:
            service_accounts.delete(ch, account_id)
        return Response(status=204)


class PauseServiceAccountView(_Accounts):
    def post(self, request, account_id):
        with changes.change(request.user) as ch:
            service_accounts.pause(ch, account_id)
        return self._answer(account_id)


class ResumeServiceAccountView(_Accounts):
    """With `not_started`: the automations and schedules that stopped with the account and cannot go on with it."""

    def post(self, request, account_id):
        with changes.change(request.user) as ch:
            service_accounts.resume(ch, account_id)
        not_started = service_accounts.start_again(account_id, request.user)
        return self._answer(account_id, not_started=not_started)


class ServiceAccountPictureView(_Accounts):
    def put(self, request, account_id):
        """A form with the file as `picture`."""
        return self._set(account_id, self._body(PictureInput)["picture"])

    def delete(self, request, account_id):
        return self._set(account_id, None)

    def _set(self, account_id, image):
        with changes.change(self.request.user) as ch:
            service_accounts.set_picture(ch, account_id, image)
        return self._answer(account_id)


class _AccountTokens(TokenWork):
    access_rule = ORG_SERVICE_ACCOUNTS_MANAGE


class ServiceAccountTokensView(_AccountTokens):
    """As a person's own tokens at `me/tokens/`, with the same answers."""

    def get(self, request, account_id):
        account = service_accounts.find(account_id)
        return Response({"results": shapes(known().filter(account=account.user).order_by("-created_at"), request.user)})

    def post(self, request, account_id):
        found = service_accounts.make_token(request.user, account_id, **self._body(NewAccountToken))
        return self._with_secret(*found, status=201)


class ServiceAccountTokenView(_AccountTokens):
    def patch(self, request, account_id, token_id):
        """The name, the areas and the places. A new end needs a new secret."""
        body = self._body(AccountToken, partial=True)
        reason = body.pop("reason", "")
        return Response(self._shown(service_accounts.change_token(request.user, account_id, token_id, body, reason)))

    def delete(self, request, account_id, token_id):
        _, goes_on = service_accounts.revoke_token(request.user, account_id, token_id)
        return Response({"goes_on": goes_on})


class RotateServiceAccountTokenView(_AccountTokens):
    def post(self, request, account_id, token_id):
        body = self._body(AccountRotation)
        found = service_accounts.rotate_token(
            request.user,
            account_id,
            token_id,
            old_ends=body["old_secret_ends"],
            expires_at=body["expires_at"],
            reason=body.get("reason", ""),
        )
        return self._with_secret(*found, status=200)


class ServiceAccountNamesView(PzAPIView):
    """Who the service accounts are whose work the caller sees. The lists of people leave them out."""

    access_rule = "signed_in"

    def get(self, request):
        accounts = service_accounts.seen_by(request.user.id)
        return Response(
            {
                "results": [
                    {
                        "id": account.user_id,
                        "display_name": account.user.display_name,
                        "avatar_url": account.user.avatar_url,
                    }
                    for account in accounts
                ]
            }
        )
