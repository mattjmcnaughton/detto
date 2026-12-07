"""SQLAlchemy models. Every record a person writes belongs to a User."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def now_column() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    """One person, identified by their OIDC issuer and subject, never by email."""

    __tablename__ = "app_user"
    __table_args__ = (UniqueConstraint("issuer", "subject"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    uuid: Mapped[UUID] = mapped_column(default=uuid4, unique=True)
    issuer: Mapped[str] = mapped_column(String(512))
    subject: Mapped[str] = mapped_column(String(512))
    email: Mapped[str] = mapped_column(String(320))
    created_at: Mapped[datetime] = now_column()


class BrowserSession(Base):
    """A signed-in browser. Only the SHA-256 digest of its cookie is stored."""

    __tablename__ = "browser_session"

    id: Mapped[int] = mapped_column(primary_key=True)
    token_digest: Mapped[str] = mapped_column(String(64), unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id", ondelete="CASCADE"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = now_column()


class LoginTransaction(Base):
    """One pending OIDC redirect: its state, nonce and PKCE verifier."""

    __tablename__ = "login_transaction"

    id: Mapped[int] = mapped_column(primary_key=True)
    state_digest: Mapped[str] = mapped_column(String(64), unique=True)
    binding_digest: Mapped[str] = mapped_column(String(64))
    nonce: Mapped[str] = mapped_column(String(128))
    verifier: Mapped[str] = mapped_column(String(128))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Idea(Base):
    """Something the author keeps coming back to. Its summary is Markdown."""

    __tablename__ = "idea"

    id: Mapped[int] = mapped_column(primary_key=True)
    uuid: Mapped[UUID] = mapped_column(default=uuid4, unique=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(300))
    summary_md: Mapped[str] = mapped_column(Text, default="", server_default="")
    created_at: Mapped[datetime] = now_column()
    updated_at: Mapped[datetime] = now_column()


class Capture(Base):
    """One typed or dictated note, kept exactly as the author wrote it (Markdown).

    A capture with no idea is unfiled: capturing never requires choosing one.
    """

    __tablename__ = "capture"

    id: Mapped[int] = mapped_column(primary_key=True)
    uuid: Mapped[UUID] = mapped_column(default=uuid4, unique=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"), index=True
    )
    idea_id: Mapped[int | None] = mapped_column(
        ForeignKey("idea.id", ondelete="SET NULL"), index=True
    )
    body_md: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = now_column()


def user_column(index: bool = True) -> Mapped[int]:
    return mapped_column(ForeignKey("app_user.id", ondelete="CASCADE"), index=index)


class Draft(Base):
    """A piece of writing in Markdown, optionally started from an idea.

    `spans` records where every character of `body_md` came from, as runs
    `[start, end, source]` covering the whole text: "typed" in the draft,
    "said" (copied from one of the author's notes) or "ai" (editor text the
    author accepted). `revision` rises on every change, so a stale save or an
    editor pass over old text is refused. `reviewed_at` records that the editor
    read this draft, which publishing's attribution rule needs.
    """

    __tablename__ = "draft"

    id: Mapped[int] = mapped_column(primary_key=True)
    uuid: Mapped[UUID] = mapped_column(default=uuid4, unique=True)
    user_id: Mapped[int] = user_column()
    idea_id: Mapped[int | None] = mapped_column(
        ForeignKey("idea.id", ondelete="SET NULL"), index=True
    )
    title: Mapped[str] = mapped_column(String(300))
    body_md: Mapped[str] = mapped_column(Text, default="", server_default="")
    spans: Mapped[list] = mapped_column(JSONB, default=list, server_default="[]")
    revision: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = now_column()
    updated_at: Mapped[datetime] = now_column()


class EditorNote(Base):
    """One margin note from the editor, anchored by a text quote with its
    surrounding context so it stays attached when the author edits around it.

    The editor never writes the draft. `suggestion` is AI text the author asked
    for on this note; `your_line` is the author's own words from a note, for a
    "your_words" note. Either reaches the draft only when the author accepts it.
    """

    __tablename__ = "editor_note"

    id: Mapped[int] = mapped_column(primary_key=True)
    uuid: Mapped[UUID] = mapped_column(default=uuid4, unique=True)
    draft_id: Mapped[int] = mapped_column(
        ForeignKey("draft.id", ondelete="CASCADE"), index=True
    )
    number: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(16))
    text: Mapped[str] = mapped_column(Text)
    quote: Mapped[str] = mapped_column(Text)
    prefix: Mapped[str] = mapped_column(String(64))
    suffix: Mapped[str] = mapped_column(String(64))
    your_line: Mapped[str | None] = mapped_column(Text)
    suggestion: Mapped[str | None] = mapped_column(Text)
    # open, dismissed, accepted, or replaced by a later editor pass.
    status: Mapped[str] = mapped_column(String(16), default="open")
    created_at: Mapped[datetime] = now_column()


class EditorProfile(Base):
    """The author's AGENTS.md for their editor. Its row also marks that their
    default rules were added."""

    __tablename__ = "editor_profile"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"), primary_key=True
    )
    instructions_md: Mapped[str] = mapped_column(Text, default="", server_default="")


class EditorRule(Base):
    """One writing rule the editor checks, which the author can switch off."""

    __tablename__ = "editor_rule"

    id: Mapped[int] = mapped_column(primary_key=True)
    uuid: Mapped[UUID] = mapped_column(default=uuid4, unique=True)
    user_id: Mapped[int] = user_column()
    text: Mapped[str] = mapped_column(String(500))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = now_column()


class WritingSample(Base):
    """Writing the author likes; the editor reads it for rhythm and word choice."""

    __tablename__ = "writing_sample"

    id: Mapped[int] = mapped_column(primary_key=True)
    uuid: Mapped[UUID] = mapped_column(default=uuid4, unique=True)
    user_id: Mapped[int] = user_column()
    title: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text)
    why: Mapped[str] = mapped_column(String(500), default="", server_default="")
    created_at: Mapped[datetime] = now_column()


class EditorSkill(Base):
    """Reusable instructions the author picks for one editor pass, such as
    blog-post or cut-20."""

    __tablename__ = "editor_skill"

    id: Mapped[int] = mapped_column(primary_key=True)
    uuid: Mapped[UUID] = mapped_column(default=uuid4, unique=True)
    user_id: Mapped[int] = user_column()
    name: Mapped[str] = mapped_column(String(60))
    description: Mapped[str] = mapped_column(String(300), default="")
    instructions: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = now_column()
