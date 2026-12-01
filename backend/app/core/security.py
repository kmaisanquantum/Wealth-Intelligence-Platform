"""Authentication and server-side authorisation.

Tenant identity is NEVER taken from the client alone: the verified token
subject is looked up in organisation memberships, and a client-supplied tenant
id is only accepted if it matches one of those memberships. Permissions come
from server-side role mappings, not from token claims.
"""
from dataclasses import dataclass
from typing import Callable, Optional, Protocol
import jwt

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "admin": frozenset({"tenant.manage", "journal.read", "journal.post", "portfolio.read", "portfolio.write"}),
    "finance_officer": frozenset({"journal.read", "journal.post"}),
    "investment_manager": frozenset({"portfolio.read", "portfolio.write", "journal.read"}),
    "analyst": frozenset({"portfolio.read", "journal.read"}),
    "auditor": frozenset({"portfolio.read", "journal.read"}),
    "investor": frozenset({"investor.self.read"}),
}


class AuthError(Exception):
    pass


@dataclass(frozen=True)
class Principal:
    user_id: str
    email: Optional[str] = None


@dataclass(frozen=True)
class Membership:
    user_id: str
    tenant_id: str
    roles: frozenset


class MembershipRepo(Protocol):
    def for_user(self, user_id: str) -> list: ...


@dataclass(frozen=True)
class TenantContext:
    principal: Principal
    tenant_id: str
    roles: frozenset

    @property
    def permissions(self) -> frozenset:
        out: set = set()
        for r in self.roles:
            out |= ROLE_PERMISSIONS.get(r, frozenset())
        return frozenset(out)


class TokenVerifier:
    def __init__(self, issuer: str, audience: str, key_resolver: Callable[[str], object]):
        self.issuer, self.audience, self.key_resolver = issuer, audience, key_resolver

    def verify(self, token: str) -> Principal:
        try:
            key = self.key_resolver(token)
            claims = jwt.decode(
                token, key, algorithms=["RS256"], audience=self.audience, issuer=self.issuer,
                options={"require": ["exp", "sub", "iss", "aud"]},
            )
        except Exception as exc:
            raise AuthError("invalid token") from exc
        return Principal(user_id=claims["sub"], email=claims.get("email"))


def jwks_key_resolver(jwks_url: str) -> Callable[[str], object]:
    client = jwt.PyJWKClient(jwks_url)
    return lambda token: client.get_signing_key_from_jwt(token).key


class TenantResolutionError(Exception):
    def __init__(self, status: int, detail: str):
        self.status, self.detail = status, detail


def resolve_tenant(principal: Principal, repo: MembershipRepo, requested: Optional[str]) -> TenantContext:
    memberships = repo.for_user(principal.user_id)
    if not memberships:
        raise TenantResolutionError(403, "no organisation membership")
    if requested:
        match = [m for m in memberships if m.tenant_id == requested]
        if not match:
            raise TenantResolutionError(403, "not a member of requested organisation")
        m = match[0]
    elif len(memberships) == 1:
        m = memberships[0]
    else:
        raise TenantResolutionError(400, "tenant must be specified")
    return TenantContext(principal=principal, tenant_id=m.tenant_id, roles=m.roles)
