"""Tenant-scoped DB sessions. The tenant id comes only from a verified TenantContext."""
import re
from sqlalchemy import text
from sqlalchemy.orm import Session

_UUID = re.compile(r"^[0-9a-fA-F-]{36}$")


def bind_tenant(session: Session, tenant_id: str) -> None:
    """Sets app.tenant_id for the current transaction only; RLS policies read it."""
    if not _UUID.match(tenant_id):
        raise ValueError("invalid tenant id")
    session.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": tenant_id})
