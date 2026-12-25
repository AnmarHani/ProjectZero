# SPDX-License-Identifier: AGPL-3.0-only

"""What a program reads that knows nothing but the address for agents: RFC 9728 and RFC 8414."""

from urllib.parse import urlsplit

from projectzero.core import branding
from projectzero.core.models import OrgSettings
from projectzero.org.tokens import service, v1
from plane.utils.host import base_host

RESOURCE = "/" + v1.MCP.rstrip("/")
PAGE = "/connect"
OF_RESOURCE = "/.well-known/oauth-protected-resource"
OF_SERVER = "/.well-known/oauth-authorization-server"
FOR_PROGRAMS = "/api/pz/connect/"


def is_on():
    return service.agents_may_sign_in(OrgSettings.get())


def issuer():
    return base_host(None, is_app=True).rstrip("/")


def is_resource(path):
    return path in (RESOURCE, RESOURCE + "/")


def is_ours(text):
    """Whether a program means the address for agents of this server. A scheme or host in capitals is the same one."""
    try:
        parts = urlsplit(text)
    except ValueError:
        return False
    origin = f"{parts.scheme}://{parts.netloc}".lower()
    return origin == issuer().lower() and is_resource(parts.path) and not parts.query and not parts.fragment


def challenge(path, was_given):
    """The header `WWW-Authenticate` of a 401. At the address for agents it says where to sign in, if that is allowed.
    `was_given` when there was a token that does not count, because the standard tells that from none."""
    if not is_resource(path) or not is_on():
        return "Bearer"
    error = 'error="invalid_token", ' if was_given else ""
    return f'Bearer {error}resource_metadata="{issuer()}{OF_RESOURCE}{path}"'


def resource(path=RESOURCE):
    """`path` as the program was given it, because it compares that with ours letter by letter."""
    return {
        "resource": issuer() + path,
        "resource_name": branding.current().product_name,
        "authorization_servers": [issuer()],
        "bearer_methods_supported": ["header"],
    }


def server():
    ours = issuer() + FOR_PROGRAMS
    return {
        "issuer": issuer(),
        "authorization_endpoint": issuer() + PAGE,
        "token_endpoint": f"{ours}token/",
        "registration_endpoint": f"{ours}register/",
        "revocation_endpoint": f"{ours}revoke/",
        "response_types_supported": ["code"],
        "response_modes_supported": ["query"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        # Programs that people install cannot keep a secret, so none is given and PKCE proves who asked.
        "token_endpoint_auth_methods_supported": ["none"],
        "revocation_endpoint_auth_methods_supported": ["none"],
        "code_challenge_methods_supported": ["S256"],
        "authorization_response_iss_parameter_supported": True,
        "client_id_metadata_document_supported": True,
    }
