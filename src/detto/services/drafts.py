"""Drafts, their provenance and the editor's notes on them. Every query is
scoped to one User.

The server owns provenance (services/provenance.py): saving from the editor box
can add only typed text, starting from an idea adds said text, and accepting a
note adds said text (the author's own line) or AI text (a rewrite they asked
for). Every change raises the draft's revision; a save or action against an
older revision is refused with 409, so two tabs never silently overwrite.
"""

from typing import TYPE_CHECKING, cast
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, select

from detto import dtos
from detto.models import Capture, Draft, EditorNote, Idea, User
from detto.services import anchors, provenance
from detto.services.ideas import own_idea

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

OPEN = "open"


def summary(draft: Draft, idea_uuid: UUID | None) -> dtos.DraftSummary:
    return dtos.DraftSummary(
        id=draft.uuid,
        title=draft.title,
        idea_id=idea_uuid,
        words=len(draft.body_md.split()),
        ai_chars=sum(e - s for s, e, src in draft.spans if src == provenance.AI),
        reviewed=draft.reviewed_at is not None,
        updated_at=draft.updated_at,
    )


def note_out(note: EditorNote, body: str) -> dtos.NoteOut:
    where = anchors.resolve(body, note.quote, note.prefix, note.suffix)
    return dtos.NoteOut(
        id=note.uuid,
        number=note.number,
        kind=cast("dtos.NoteKind", note.kind),
        text=note.text,
        quote=note.quote,
        your_line=note.your_line,
        suggestion=note.suggestion,
        start=where[0] if where else None,
        end=where[1] if where else None,
    )


async def _idea_uuid(session: "AsyncSession", draft: Draft) -> UUID | None:
    if draft.idea_id is None:
        return None
    return await session.scalar(select(Idea.uuid).where(Idea.id == draft.idea_id))


async def own_draft(
    session: "AsyncSession", user: User, uuid: UUID, *, lock: bool = False
) -> Draft:
    query = select(Draft).where(Draft.uuid == uuid, Draft.user_id == user.id)
    draft = await session.scalar(query.with_for_update() if lock else query)
    if draft is None:
        raise HTTPException(404, "Draft not found.")
    return draft


def check_revision(draft: Draft, revision: int) -> None:
    if draft.revision != revision:
        raise HTTPException(
            409, "This draft changed somewhere else. Reload it to see the latest."
        )


async def detail(session: "AsyncSession", draft: Draft) -> dtos.DraftDetail:
    notes = (
        await session.scalars(
            select(EditorNote)
            .where(EditorNote.draft_id == draft.id, EditorNote.status == OPEN)
            .order_by(EditorNote.number)
        )
    ).all()
    return dtos.DraftDetail(
        **summary(draft, await _idea_uuid(session, draft)).model_dump(),
        body_md=draft.body_md,
        spans=[dtos.Span(start=s, end=e, source=src) for s, e, src in draft.spans],
        revision=draft.revision,
        notes=[note_out(n, draft.body_md) for n in notes],
    )


async def list_drafts(session: "AsyncSession", user: User) -> dtos.DraftList:
    async with session.begin():
        rows = (
            await session.execute(
                select(Draft, Idea.uuid)
                .outerjoin(Idea, Idea.id == Draft.idea_id)
                .where(Draft.user_id == user.id)
                .order_by(Draft.updated_at.desc(), Draft.id.desc())
            )
        ).all()
    return dtos.DraftList(drafts=[summary(d, idea) for d, idea in rows])


async def get_draft(
    session: "AsyncSession", user: User, uuid: UUID
) -> dtos.DraftDetail:
    async with session.begin():
        return await detail(session, await own_draft(session, user, uuid))


async def idea_notes(
    session: "AsyncSession", idea_id: int, ids: list[UUID] | None = None
) -> list[Capture]:
    """An idea's captures, oldest first, or the listed ones in the order given."""
    captures = (
        await session.scalars(
            select(Capture)
            .where(Capture.idea_id == idea_id)
            .order_by(Capture.created_at, Capture.id)
        )
    ).all()
    if ids is None:
        return list(captures)
    by_id = {c.uuid: c for c in captures}
    if any(i not in by_id for i in ids):
        raise HTTPException(404, "Note not found.")
    return [by_id[i] for i in ids]


async def create_draft(
    session: "AsyncSession", user: User, body: dtos.DraftCreate
) -> dtos.DraftDetail:
    async with session.begin():
        idea = None
        text, runs = "", []
        if body.idea_id is not None:
            idea = await own_idea(session, user, body.idea_id)
            notes = await idea_notes(session, idea.id, body.capture_ids)
            pieces: list[tuple[str, str]] = []
            for i, note in enumerate(notes):
                if i:
                    pieces.append(("\n\n", provenance.TYPED))
                pieces.append((note.body_md.strip(), provenance.SAID))
            text, runs = provenance.concat(*pieces)
        elif body.capture_ids:
            raise HTTPException(422, "Choose the idea those notes belong to.")
        draft = Draft(
            user_id=user.id,
            idea_id=idea.id if idea else None,
            title=body.title,
            body_md=text,
            spans=runs,
        )
        session.add(draft)
        await session.flush()
        await session.refresh(draft)
        return await detail(session, draft)


async def save_draft(
    session: "AsyncSession", user: User, uuid: UUID, body: dtos.DraftSave
) -> dtos.DraftDetail:
    async with session.begin():
        draft = await own_draft(session, user, uuid, lock=True)
        check_revision(draft, body.revision)
        if body.body_md != draft.body_md or body.title != draft.title:
            draft.spans = provenance.remap(draft.body_md, body.body_md, draft.spans)
            draft.body_md, draft.title = body.body_md, body.title
            draft.revision += 1
            draft.updated_at = func.now()
            await session.flush()
            await session.refresh(draft)
        return await detail(session, draft)


async def delete_draft(session: "AsyncSession", user: User, uuid: UUID) -> None:
    async with session.begin():
        await session.delete(await own_draft(session, user, uuid))


async def own_note(session: "AsyncSession", draft: Draft, uuid: UUID) -> EditorNote:
    note = await session.scalar(
        select(EditorNote).where(
            EditorNote.uuid == uuid,
            EditorNote.draft_id == draft.id,
            EditorNote.status == OPEN,
        )
    )
    if note is None:
        raise HTTPException(404, "That note is no longer open.")
    return note


async def dismiss_note(
    session: "AsyncSession", user: User, draft_uuid: UUID, note_uuid: UUID
) -> dtos.DraftDetail:
    async with session.begin():
        draft = await own_draft(session, user, draft_uuid, lock=True)
        note = await own_note(session, draft, note_uuid)
        note.status = "dismissed"
        await session.flush()
        return await detail(session, draft)


async def accept_note(
    session: "AsyncSession",
    user: User,
    draft_uuid: UUID,
    note_uuid: UUID,
    body: dtos.NoteAction,
) -> dtos.DraftDetail:
    """Put the note's text into the draft: the author's own line as said text,
    or the rewrite they asked for as AI text. Nothing else ever edits a draft
    on the editor's behalf."""
    async with session.begin():
        draft = await own_draft(session, user, draft_uuid, lock=True)
        check_revision(draft, body.revision)
        note = await own_note(session, draft, note_uuid)
        if note.suggestion is not None:
            text, source = note.suggestion, provenance.AI
        elif note.kind == "your_words" and note.your_line:
            text, source = note.your_line, provenance.SAID
        else:
            raise HTTPException(422, "This note has nothing to put in the draft.")
        where = anchors.resolve(draft.body_md, note.quote, note.prefix, note.suffix)
        if where is None:
            raise HTTPException(
                409, "You’ve changed that passage since. Dismiss the note instead."
            )
        start, end = where
        if source == provenance.SAID:
            # Your line stands in for the whole sentence the note is on.
            start, end = anchors.sentence_around(draft.body_md, start, end)
        draft.body_md, draft.spans = provenance.replace(
            draft.body_md, draft.spans, start, end, text, source
        )
        draft.revision += 1
        draft.updated_at = func.now()
        note.status = "accepted"
        await session.flush()
        await session.refresh(draft)
        return await detail(session, draft)
