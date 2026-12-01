from decimal import Decimal
from fastapi import Depends, FastAPI, Header, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel
from app.api.deps import current_context, require_permission
from app.core.config import get_settings
from app.core.security import TenantContext
from app.domains.financial.journal import JournalEntry, JournalError, Line

app = FastAPI(title="Kayem Wealth & Investment Intelligence API", version="0.1.0")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
def ready():
    return {"status": "ready"}  # TODO: check DB/Redis once the DB layer is wired


@app.get("/metrics")
def metrics(authorization: str | None = Header(default=None)):
    token = get_settings().metrics_token
    if not token or authorization != f"Bearer {token}":
        raise HTTPException(401, "unauthorised")
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/api/v1/me")
def me(ctx: TenantContext = Depends(current_context)):
    return {"user_id": ctx.principal.user_id, "tenant_id": ctx.tenant_id,
            "roles": sorted(ctx.roles), "permissions": sorted(ctx.permissions)}


class LineIn(BaseModel):
    account_id: str
    currency: str
    debit: Decimal = Decimal(0)
    credit: Decimal = Decimal(0)
    fx_rate: Decimal = Decimal(1)


class JournalIn(BaseModel):
    base_currency: str
    lines: list[LineIn]


@app.post("/api/v1/journals/validate")
def validate_journal(body: JournalIn, ctx: TenantContext = Depends(require_permission("journal.post"))):
    """Validation only (nothing is persisted yet)."""
    try:
        e = JournalEntry(base_currency=body.base_currency)
        for l in body.lines:
            e.add_line(Line(**l.model_dump()))
        e.validate()
    except JournalError as ex:
        raise HTTPException(422, str(ex))
    d, c = e.totals()
    return {"balanced": True, "total_debits": str(d), "total_credits": str(c)}
