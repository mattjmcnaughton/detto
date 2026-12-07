"""Integration tests run against a real Postgres (TEST_DATABASE_URL), migrated to
head, with a fake OIDC provider standing in for Auth0."""

import os
import subprocess
from collections.abc import Iterator
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import NullPool, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from detto import db
from detto.app import create_app
from detto.config import Settings

DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5432/detto_test",
)
ISSUER = "https://issuer.example/"
ORIGIN = "https://testserver"
ALLOWED = "author@example.com"


class FakeOIDC:
    """Echoes the nonce back; the 'code' names which identity signs in."""

    identities: dict[str, dict] = {}

    def configured(self) -> None:
        pass

    async def authorization_url(self, state: str, nonce: str, verifier: str) -> str:
        self.nonce = nonce
        return f"{ISSUER}authorize?state={state}"

    async def identity(self, code: str, nonce: str, verifier: str) -> dict:
        assert nonce == self.nonce
        return self.identities[code]


@pytest.fixture(scope="session", autouse=True)
def database() -> None:
    env = {**os.environ, "DATABASE_URL": DATABASE_URL}
    subprocess.run(["alembic", "upgrade", "head"], check=True, env=env)
    # Each TestClient request may run on its own event loop: no pooled connections.
    db.engine = create_async_engine(DATABASE_URL, poolclass=NullPool)
    db.async_session = async_sessionmaker(
        db.engine, class_=AsyncSession, expire_on_commit=False
    )


@pytest.fixture(autouse=True)
def clean_tables() -> Iterator[None]:
    yield
    import asyncio

    async def truncate() -> None:
        async with db.engine.begin() as conn:
            await conn.execute(
                text(
                    "TRUNCATE editor_note, draft, editor_rule, editor_skill,"
                    " writing_sample, editor_profile, capture, idea,"
                    " browser_session, login_transaction,"
                    " app_user RESTART IDENTITY CASCADE"
                )
            )

    asyncio.run(truncate())


@pytest.fixture
def settings() -> Settings:
    return Settings(
        database_url=DATABASE_URL,
        browser_origin=ORIGIN,
        browser_csrf_secret="x" * 32,
        oidc_issuer=ISSUER,
        oidc_client_id="client",
        oidc_allowed_emails=[ALLOWED, "second@example.com"],
        editor_model="stub",
    )


@pytest.fixture
def make_client(settings: Settings):
    """A client signed in as the identity `code` names, with CSRF headers set."""
    oidc = FakeOIDC()
    oidc.identities = {
        "author": {
            "iss": ISSUER,
            "sub": "auth0|author",
            "email": ALLOWED,
            "email_verified": True,
        },
        "second": {
            "iss": ISSUER,
            "sub": "auth0|second",
            "email": "second@example.com",
            "email_verified": True,
        },
        "stranger": {
            "iss": ISSUER,
            "sub": "auth0|stranger",
            "email": "stranger@example.com",
            "email_verified": True,
        },
        "unverified": {
            "iss": ISSUER,
            "sub": "auth0|unverified",
            "email": ALLOWED,
            "email_verified": False,
        },
    }
    app = create_app(settings, oidc_provider=oidc)

    def sign_in(code: str) -> TestClient:
        client = TestClient(app, base_url=ORIGIN, follow_redirects=False)
        login = client.get("/api/auth/login")
        assert login.status_code == 302
        state = parse_qs(urlsplit(login.headers["location"]).query)["state"][0]
        done = client.get(f"/api/auth/callback?state={state}&code={code}")
        assert done.status_code == 303
        if done.headers["location"] == "/":
            csrf = client.get("/api/auth/session").json()["csrf_token"]
            client.headers.update({"origin": ORIGIN, "x-csrf-token": csrf})
        return client

    return sign_in
