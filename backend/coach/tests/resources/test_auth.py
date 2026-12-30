"""Google's own library checks tokens signed here, with only its key download faked."""

import json
import time
from types import SimpleNamespace

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from google.auth import crypt, jwt
from google.auth.exceptions import TransportError

from app.main import app
from app.models import now
from app.resources.dependencies import get_db
from app.services import google


def make_key():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    public = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    return private.decode(), public.decode()


GOOGLE_KEY, GOOGLE_PUBLIC = make_key()
FORGED_KEY, _ = make_key()


def google_token(key=GOOGLE_KEY, **changes):
    claims = {
        "iss": "https://accounts.google.com",
        "aud": "ios-app",
        "sub": "google-1",
        "email": "a@example.com",
        "name": "Ada",
        "iat": int(time.time()),
        "exp": int(time.time()) + 3600,
    } | changes
    claims = {k: v for k, v in claims.items() if v is not None}
    return jwt.encode(crypt.RSASigner.from_string(key, key_id="k1"), claims).decode()


@pytest.fixture
async def http(db, monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_IDS", "web-app, ios-app")
    monkeypatch.setenv("SIGN_IN_DAYS", "30")
    keys = SimpleNamespace(status=200, data=json.dumps({"k1": GOOGLE_PUBLIC}).encode())
    monkeypatch.setattr(google, "Request", lambda: lambda *_, **__: keys)
    app.dependency_overrides[get_db] = lambda: db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


async def sign_in(http, **changes):
    res = await http.post("/auth/google", json={"idToken": google_token(**changes)})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['token']}"}


async def test_sign_in_then_out(http, db):
    phone, laptop = await sign_in(http), await sign_in(http, aud="web-app")
    assert await db.users.count_documents({}) == 1
    me = await http.get("/me", headers=phone)
    assert (me.json()["name"], me.json()["email"]) == ("Ada", "a@example.com")

    assert (await http.post("/auth/sign-out", headers=phone)).status_code == 204
    assert (await http.get("/me", headers=phone)).status_code == 401
    assert (await http.get("/me", headers=laptop)).status_code == 200


async def test_people_are_matched_by_google_id_not_email(http, db):
    await sign_in(http)
    await sign_in(http, email="new@example.com")
    assert await db.users.count_documents({}) == 1
    await sign_in(http, sub="google-2")
    assert await db.users.count_documents({}) == 2


@pytest.mark.parametrize(
    "bad",
    [
        {"key": FORGED_KEY},
        {"aud": "another-app"},
        {"iss": "https://evil.example.com"},
        {"iat": int(time.time()) - 7200, "exp": int(time.time()) - 3600},
        {"email": None},
        {"sub": None},
    ],
    ids=["forged", "another app", "wrong issuer", "expired", "no email", "no user ID"],
)
async def test_rejects_bad_google_tokens(http, db, bad):
    res = await http.post("/auth/google", json={"idToken": google_token(**bad)})
    assert res.status_code == 401
    assert await db.users.count_documents({}) == await db.logins.count_documents({}) == 0


async def test_rejects_text_that_is_not_a_token(http):
    for text in ("nonsense", "a.b.c", "é.é.é"):
        assert (await http.post("/auth/google", json={"idToken": text})).status_code == 401


async def test_google_being_down_is_not_the_users_fault(http, monkeypatch):
    def down(*_, **__):
        raise TransportError("secret details")

    monkeypatch.setattr(google, "Request", lambda: down)
    res = await http.post("/auth/google", json={"idToken": google_token()})
    assert res.status_code == 503 and "secret" not in res.text


async def test_logins_expire_and_tokens_are_not_stored(http, db):
    headers = await sign_in(http)
    assert headers["Authorization"].split()[1] not in str(await db.logins.find_one())
    await db.logins.update_one({}, {"$set": {"expiresAt": now()}})
    assert (await http.get("/me", headers=headers)).status_code == 401


async def test_every_endpoint_needs_sign_in_unless_listed(http):
    """A new endpoint fails here if it forgets to ask who the user is."""
    public = {("get", "/health"), ("get", "/privacy"), ("post", "/auth/google")}
    for path, methods in app.openapi()["paths"].items():
        for method in methods:
            if (method, path) not in public:
                res = await http.request(method, path, json={})
                assert res.status_code == 401, (method, path)
