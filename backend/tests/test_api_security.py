from tests.conftest import T_A, T_B

LINES = {"base_currency": "PGK", "lines": [
    {"account_id": "a", "currency": "PGK", "debit": "50"},
    {"account_id": "b", "currency": "PGK", "credit": "50"}]}


def h(tok, tenant=None):
    out = {"Authorization": f"Bearer {tok}"}
    if tenant:
        out["X-Tenant-ID"] = tenant
    return out


def test_health_public(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_metrics_not_public(client):
    assert client.get("/metrics").status_code == 401


def test_no_token_401(client):
    assert client.get("/api/v1/me").status_code == 401


def test_bad_token_401(client, key):
    import jwt, time
    bad = jwt.encode({"sub": "alice", "iss": "evil", "aud": "kayem-api", "exp": int(time.time()) + 60}, key, "RS256")
    assert client.get("/api/v1/me", headers=h(bad)).status_code == 401


def test_expired_token_401(client, token):
    assert client.get("/api/v1/me", headers=h(token("alice", exp=1))).status_code == 401


def test_tenant_derived_from_membership(client, token):
    r = client.get("/api/v1/me", headers=h(token("alice")))
    assert r.json()["tenant_id"] == T_A


def test_tenant_a_user_cannot_claim_tenant_b(client, token):
    assert client.get("/api/v1/me", headers=h(token("alice"), T_B)).status_code == 403


def test_user_without_membership_403(client, token):
    assert client.get("/api/v1/me", headers=h(token("stranger"))).status_code == 403


def test_multi_tenant_user_must_choose_and_gets_per_tenant_roles(client, token):
    assert client.get("/api/v1/me", headers=h(token("multi"))).status_code == 400
    a = client.get("/api/v1/me", headers=h(token("multi"), T_A)).json()
    b = client.get("/api/v1/me", headers=h(token("multi"), T_B)).json()
    assert "journal.post" not in a["permissions"] and "journal.post" in b["permissions"]


def test_finance_officer_can_validate_journal(client, token):
    r = client.post("/api/v1/journals/validate", json=LINES, headers=h(token("alice")))
    assert r.status_code == 200 and r.json()["total_debits"] == "50.00"


def test_analyst_cannot_post_journal(client, token):
    assert client.post("/api/v1/journals/validate", json=LINES, headers=h(token("bob"))).status_code == 403


def test_investor_has_no_staff_permissions(client, token):
    assert client.post("/api/v1/journals/validate", json=LINES, headers=h(token("inv"))).status_code == 403


def test_unbalanced_returns_422(client, token):
    bad = {**LINES, "lines": [LINES["lines"][0], {**LINES["lines"][1], "credit": "49"}]}
    assert client.post("/api/v1/journals/validate", json=bad, headers=h(token("alice"))).status_code == 422
