from typing import Optional
from fastapi import Depends, Header, HTTPException
from app.core.config import get_settings
from app.core.security import (AuthError, MembershipRepo, TenantContext, TenantResolutionError,
                               TokenVerifier, jwks_key_resolver, resolve_tenant)


def get_verifier() -> TokenVerifier:  # overridden in tests
    s = get_settings()
    return TokenVerifier(s.oidc_issuer, s.oidc_audience, jwks_key_resolver(s.oidc_jwks_url))


def get_membership_repo() -> MembershipRepo:  # SQL-backed implementation comes with the DB layer
    raise HTTPException(503, "membership store not configured")


def current_context(
    authorization: Optional[str] = Header(default=None),
    x_tenant_id: Optional[str] = Header(default=None),
    verifier: TokenVerifier = Depends(get_verifier),
    repo: MembershipRepo = Depends(get_membership_repo),
) -> TenantContext:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "missing bearer token")
    try:
        principal = verifier.verify(authorization[7:])
    except AuthError:
        raise HTTPException(401, "invalid token")
    try:
        return resolve_tenant(principal, repo, x_tenant_id)
    except TenantResolutionError as e:
        raise HTTPException(e.status, e.detail)


def require_permission(perm: str):
    def dep(ctx: TenantContext = Depends(current_context)) -> TenantContext:
        if perm not in ctx.permissions:
            raise HTTPException(403, "permission denied")
        return ctx
    return dep
