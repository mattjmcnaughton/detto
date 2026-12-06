"""Browser sign-in: login transactions, admission, and sessions (after accanto).

Cookies hold random tokens; the database holds only their SHA-256 digests.
"""

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as upsert
from sqlalchemy.ext.asyncio import AsyncSession

from detto.config import Settings
from detto.models import BrowserSession, LoginTransaction, User


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def csrf_token(session_token: str, config: Settings) -> str:
    return hmac.new(
        config.browser_csrf_secret.get_secret_value().encode(),
        session_token.encode(),
        hashlib.sha256,
    ).hexdigest()


async def begin_login(session: AsyncSession) -> tuple[str, str, str, str]:
    """Record a pending redirect; return its state, cookie binding, nonce, verifier."""
    state, binding, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(4))
    async with session.begin():
        await session.execute(
            delete(LoginTransaction).where(
                LoginTransaction.expires_at <= datetime.now(UTC)
            )
        )
        session.add(
            LoginTransaction(
                state_digest=digest(state),
                binding_digest=digest(binding),
                nonce=nonce,
                verifier=verifier,
                expires_at=datetime.now(UTC) + timedelta(minutes=10),
            )
        )
    return state, binding, nonce, verifier


async def consume_login(
    session: AsyncSession, state: str, binding: str
) -> LoginTransaction:
    """Delete and return the matching transaction; each one is usable once."""
    async with session.begin():
        row = await session.scalar(
            delete(LoginTransaction)
            .where(
                LoginTransaction.state_digest == digest(state),
                LoginTransaction.binding_digest == digest(binding),
            )
            .returning(LoginTransaction)
        )
    if row is None or row.expires_at <= datetime.now(UTC):
        raise HTTPException(401, "Sign-in expired or is invalid. Start again.")
    return row


def admitted(claims: dict, config: Settings) -> bool:
    return (
        claims.get("iss") == config.oidc_issuer
        and claims.get("email_verified") is True
        and claims.get("email") in config.oidc_allowed_emails
    )


async def admit_identity(session: AsyncSession, claims: dict, config: Settings) -> str:
    """Find or create the User for this (issuer, subject) and issue a session token.

    A matching email never links a new subject to an existing User.
    """
    token = secrets.token_urlsafe(32)
    async with session.begin():
        await session.execute(
            upsert(User)
            .values(issuer=config.oidc_issuer, subject=claims["sub"], email="")
            .on_conflict_do_nothing(index_elements=["issuer", "subject"])
        )
        user = await session.scalar(
            select(User).where(
                User.issuer == config.oidc_issuer, User.subject == claims["sub"]
            )
        )
        assert user is not None
        user.email = claims["email"]
        session.add(
            BrowserSession(
                token_digest=digest(token),
                user_id=user.id,
                expires_at=datetime.now(UTC) + timedelta(hours=config.session_hours),
            )
        )
    return token


async def resolve_session(
    session: AsyncSession, token: str, config: Settings
) -> User | None:
    """The signed-in User for a session cookie, or None when it is unknown,
    expired, or its email has left the allowlist."""
    async with session.begin():
        user = await session.scalar(
            select(User)
            .join(BrowserSession, BrowserSession.user_id == User.id)
            .where(
                BrowserSession.token_digest == digest(token),
                BrowserSession.expires_at > datetime.now(UTC),
            )
        )
    if user is None or user.email not in config.oidc_allowed_emails:
        return None
    return user


async def revoke_session(session: AsyncSession, token: str) -> None:
    async with session.begin():
        await session.execute(
            delete(BrowserSession).where(BrowserSession.token_digest == digest(token))
        )
