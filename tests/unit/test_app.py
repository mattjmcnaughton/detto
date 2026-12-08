from fastapi.testclient import TestClient

from detto.app import create_app
from detto.config import Settings


def test_api_docs_are_off_for_a_public_https_origin() -> None:
    public = TestClient(create_app(Settings(browser_origin="https://detto.example")))
    for path in ("/docs", "/openapi.json"):
        assert public.get(path).status_code == 404
    local = TestClient(create_app(Settings(browser_origin="http://localhost:5173")))
    assert local.get("/openapi.json").status_code == 200


def test_api_routes_need_a_session() -> None:
    client = TestClient(create_app(Settings()))
    assert client.get("/api/ideas").status_code == 401


def test_login_answers_503_until_sign_in_is_configured() -> None:
    client = TestClient(create_app(Settings()), follow_redirects=False)
    assert client.get("/api/auth/login").status_code == 503


def test_the_allowlist_ignores_email_case_on_both_sides() -> None:
    config = Settings(oidc_allowed_emails=[" Me@Example.com "])
    assert config.email_allowed("me@EXAMPLE.com")
    assert not config.email_allowed("you@example.com")
    assert not config.email_allowed(None)
