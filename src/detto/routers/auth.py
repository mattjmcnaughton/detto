"""Browser sign-in routes and the signed-in-user dependency."""

import hmac
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession

from detto.db import get_session
from detto.models import User
from detto.services import auth

router = APIRouter(prefix="/api/auth", tags=["auth"])

SESSION_COOKIE = "detto_session"
LOGIN_COOKIE = "detto_login"
Session = Annotated[AsyncSession, Depends(get_session)]


def no_store(response: Response) -> Response:
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


def set_cookie(response: Response, name: str, value: str, max_age: int) -> None:
    response.set_cookie(
        name, value, max_age=max_age, secure=True, httponly=True, samesite="lax"
    )


async def current_user(request: Request, session: Session) -> User:
    """The signed-in User. Writes also need a same-origin CSRF token."""
    config = request.app.state.settings
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(401, "Sign in first.")
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        expected = auth.csrf_token(token, config)
        if request.headers.get("origin") != config.browser_origin.rstrip(
            "/"
        ) or not hmac.compare_digest(
            request.headers.get("x-csrf-token", "").encode(), expected.encode()
        ):
            raise HTTPException(403, "Refresh the page before trying again.")
    user = await auth.resolve_session(session, token, config)
    if user is None:
        raise HTTPException(401, "Sign in first.")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


@router.get("/login")
async def login(request: Request, session: Session) -> Response:
    provider = request.app.state.oidc_provider
    provider.configured()
    state, binding, nonce, verifier = await auth.begin_login(session)
    try:
        url = await provider.authorization_url(state, nonce, verifier)
    except Exception:
        raise HTTPException(503, "Sign-in provider is unavailable.") from None
    response = no_store(RedirectResponse(url, status_code=302))
    set_cookie(response, LOGIN_COOKIE, binding, 600)
    return response


@router.get("/callback")
async def callback(request: Request, session: Session) -> Response:
    query = request.query_params
    # Keep the authorization code out of any access log.
    request.scope["query_string"] = b""
    state, code, binding = (
        query.get("state"),
        query.get("code"),
        request.cookies.get(LOGIN_COOKIE),
    )
    if not state or not binding:
        raise HTTPException(401, "Sign-in expired or is invalid. Start again.")
    transaction = await auth.consume_login(session, state, binding)
    if not code or query.get("error"):
        raise HTTPException(401, "Sign-in was not completed. Start again.")
    try:
        claims = await request.app.state.oidc_provider.identity(
            code, transaction.nonce, transaction.verifier
        )
    except Exception:
        raise HTTPException(401, "Sign-in could not be verified.") from None
    config = request.app.state.settings
    if not auth.admitted(claims, config):
        return no_store(RedirectResponse("/?refused=1", status_code=303))
    token = await auth.admit_identity(session, claims, config)
    response = no_store(RedirectResponse("/", status_code=303))
    set_cookie(response, SESSION_COOKIE, token, config.session_hours * 3600)
    response.delete_cookie(LOGIN_COOKIE, secure=True, httponly=True, samesite="lax")
    return response


@router.get("/session")
async def current_session(request: Request, user: CurrentUser) -> Response:
    token = request.cookies[SESSION_COOKIE]
    return no_store(
        JSONResponse(
            {
                "email": user.email,
                "csrf_token": auth.csrf_token(token, request.app.state.settings),
            }
        )
    )


@router.post("/logout")
async def logout(request: Request, session: Session, user: CurrentUser) -> Response:
    await auth.revoke_session(session, request.cookies[SESSION_COOKIE])
    response = no_store(JSONResponse({"signed_out": True}))
    response.delete_cookie(SESSION_COOKIE, secure=True, httponly=True, samesite="lax")
    return response
