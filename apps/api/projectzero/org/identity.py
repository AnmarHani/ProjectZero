# SPDX-License-Identifier: AGPL-3.0-only

"""Which account a sign-in opens.

The permanent ID that the provider has for a person decides. An address decides only at their first sign-in with that
provider, and only when the provider has verified it and it is on an approved domain: the address of somebody who left
is given to the next person, the ID never is.
"""

from django.db import transaction

from projectzero.core import audit, notify
from projectzero.core.permissions import ORG_SIGNIN_MANAGE, ORGANIZATION
from projectzero.org import access
from projectzero.org.models import Provider
from plane.authentication.adapter.error import AUTHENTICATION_ERROR_CODES, AuthenticationException
from plane.db.models import Account, User

PASSWORD = "email"  # Plane's name for it
GOOGLE = "google"

# Beside Plane's. The sign-in page knows them by number (`apps/web/projectzero/signin/refusal.tsx`).
CODES = {**AUTHENTICATION_ERROR_CODES, "IDENTITY_REUSED": 5801, "DOMAIN_NOT_ALLOWED": 5802, "JOIN_WAITING": 5803}

NOTICE = "signin.identity_reused"
notify.register_kind(NOTICE, about_item=False)
audit.register_action("signin.refused_identity_reused", "person", keys=("provider", "domain"))
audit.register_action("signin.refused_domain", "signin", keys=("provider", "domain"))


def approved_domains(provider):
    return Provider.objects.filter(provider=provider).values_list("allowed_domains", flat=True).first() or []


def domain_of(email):
    return email.rpartition("@")[2].lower()


def is_member(provider, hd, domains):
    """Whether the provider says that the account belongs to the organization. Anybody can open a Google account of
    their own with a work address, and keep it after they left. Only `hd` tells it from one of the organization's."""
    return bool(domains) and (provider != GOOGLE or (hd or "").lower() in domains)


def is_allowed(provider, email, hd, domains):
    """Whether the address of the account counts."""
    return is_member(provider, hd, domains) and domain_of(email) in domains


def resolve_user(provider, provider_account_id, email, email_verified, hd=None):
    """The account to open, or None when the person has none yet. Plane's adapter calls it (patch P1)."""
    user = _find(provider, provider_account_id, email, email_verified, hd)
    # Plane lets an inactive account in, and activates it, when it never signed out. Here it was deactivated.
    if user and not user.is_active:
        raise _refusal("USER_ACCOUNT_DEACTIVATED", email)
    return user


def _find(provider, provider_account_id, email, email_verified, hd):
    if provider == PASSWORD:
        return User.objects.filter(email=email).first()
    if not provider_account_id:
        raise _refusal("OAUTH_NOT_CONFIGURED", email)
    domains = approved_domains(provider)
    if not is_member(provider, hd, domains):
        raise _wrong_domain(provider, email, domains)
    known = Account.objects.filter(provider=provider, provider_account_id=provider_account_id).first()
    if known:
        return known.user

    if not email_verified:
        raise _refusal("OAUTH_PROVIDER_UNVERIFIED_EMAIL", email)
    if not is_allowed(provider, email, hd, domains):
        raise _wrong_domain(provider, email, domains)
    user = User.objects.filter(email=email).first()
    if user and user.accounts.filter(provider=provider).exists():
        raise _reused(provider, user)
    return user


def _wrong_domain(provider, email, domains):
    with transaction.atomic():
        audit.record("signin.refused_domain", actor=None, after={"provider": provider, "domain": domain_of(email)})
    return _refusal("DOMAIN_NOT_ALLOWED", email, domain=",".join(domains))


def _reused(provider, user):
    """The address now belongs to somebody else. They must not open the account of the person who had it before."""
    with transaction.atomic():
        about = {"provider": provider, "domain": domain_of(user.email)}
        audit.record("signin.refused_identity_reused", actor=None, target_id=user.id, after=about)
        notify.send(
            NOTICE,
            access.holders(ORG_SIGNIN_MANAGE, {ORGANIZATION: True}),
            title_key="people.identity_reused_title",
            text_key="people.identity_reused_text",
            params={"email": user.email},
        )
    return _refusal("IDENTITY_REUSED", user.email)


def refusal(name, email, **more):
    return _refusal(name, email, **more)


def _refusal(name, email, **more):
    return AuthenticationException(CODES[name], name, {"email": email, **more})
