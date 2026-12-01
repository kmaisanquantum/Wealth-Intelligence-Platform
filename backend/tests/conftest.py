import time
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from app.api.deps import get_membership_repo, get_verifier
from app.core.security import Membership, TokenVerifier
from app.main import app

ISS, AUD = "https://idp.test/realms/kayem", "kayem-api"
T_A, T_B = "11111111-1111-1111-1111-111111111111", "22222222-2222-2222-2222-222222222222"


class Repo:
    data = {
        "alice": [Membership("alice", T_A, frozenset({"finance_officer"}))],
        "bob": [Membership("bob", T_B, frozenset({"analyst"}))],
        "multi": [Membership("multi", T_A, frozenset({"analyst"})), Membership("multi", T_B, frozenset({"admin"}))],
        "inv": [Membership("inv", T_A, frozenset({"investor"}))],
    }
    def for_user(self, uid):
        return self.data.get(uid, [])


@pytest.fixture(scope="session")
def key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def client(key):
    app.dependency_overrides[get_verifier] = lambda: TokenVerifier(ISS, AUD, lambda t: key.public_key())
    app.dependency_overrides[get_membership_repo] = lambda: Repo()
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def token(key):
    def make(sub, **over):
        claims = {"sub": sub, "iss": ISS, "aud": AUD, "exp": int(time.time()) + 300, **over}
        return jwt.encode(claims, key, algorithm="RS256")
    return make
