"""Run the editor over a draft, and rewrite one passage when the author asks.

The model call runs outside any database transaction: read what the editor
needs, call the model with a timeout, then store the result. Notes from a pass
replace the open notes of the previous pass. The author may keep writing while
the editor reads; text-quote anchors place the notes in whatever the draft is
when they arrive.

Privacy: logs and errors carry outcomes, counts and timings only, never draft
text, notes, rules, samples or skills. Detto exports no traces, so pydantic-ai
spans (which hold whole prompts) never leave the process.
"""

import asyncio
import time
from functools import cache
from typing import TYPE_CHECKING
from uuid import UUID

import structlog
from fastapi import HTTPException
from sqlalchemy import func, update

from detto import dtos
from detto.agents.editor import Material, build_reviewer, build_rewriter
from detto.config import Settings
from detto.models import Draft, EditorNote, User
from detto.services import anchors, drafts, editor_model, tuning

if TYPE_CHECKING:
    from pydantic_ai.models import Model
    from sqlalchemy.ext.asyncio import AsyncSession

log = structlog.get_logger(__name__)
# Author notes beyond this are left out of the prompt, newest kept.
MAX_NOTE_CHARS = 60_000


@cache
def reviewer():
    return build_reviewer()


@cache
def rewriter():
    return build_rewriter()


def _model(config: Settings) -> "Model":
    try:
        return editor_model.resolve(config)
    except editor_model.EditorUnavailableError as error:
        raise HTTPException(503, str(error)) from None


async def _read(
    session: "AsyncSession", user: User, draft_uuid: UUID, revision: int, skill
) -> tuple[Draft, Material]:
    async with session.begin():
        draft = await drafts.own_draft(session, user, draft_uuid)
        drafts.check_revision(draft, revision)
        material = await tuning.material(session, user, skill)
        notes: list[str] = []
        if draft.idea_id is not None:
            size = 0
            for capture in reversed(await drafts.idea_notes(session, draft.idea_id)):
                size += len(capture.body_md)
                if size > MAX_NOTE_CHARS:
                    break
                notes.insert(0, capture.body_md)
    material.draft, material.title, material.author_notes = (
        draft.body_md,
        draft.title,
        notes,
    )
    return draft, material


async def _run(agent, prompt: str, material: Material, config: Settings, what: str):
    model = _model(config)
    started = time.monotonic()
    try:
        async with asyncio.timeout(config.editor_timeout):
            result = await agent.run(prompt, deps=material, model=model)
    except Exception as error:
        log.warning(f"editor_{what}_failed", error=type(error).__name__)
        raise HTTPException(
            502, "The editor couldn’t finish. Try again in a moment."
        ) from None
    usage = result.usage
    log.info(
        f"editor_{what}",
        ms=round((time.monotonic() - started) * 1000),
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
    )
    return result.output


async def review(
    session: "AsyncSession",
    user: User,
    draft_uuid: UUID,
    body: dtos.ReviewRequest,
    config: Settings,
) -> dtos.DraftDetail:
    from detto.agents.editor import review_prompt

    _model(config)  # Refuse before reading anything if the editor is off.
    draft, material = await _read(
        session, user, draft_uuid, body.revision, body.skill_id
    )
    if not material.draft.strip():
        raise HTTPException(422, "Write something first.")
    output = await _run(reviewer(), review_prompt(material), material, config, "review")
    async with session.begin():
        draft = await drafts.own_draft(session, user, draft_uuid, lock=True)
        await session.execute(
            update(EditorNote)
            .where(EditorNote.draft_id == draft.id, EditorNote.status == drafts.OPEN)
            .values(status="replaced")
        )
        for number, note in enumerate(output.notes, 1):
            # Anchor in the text the editor read: its quote is unique there.
            start = anchors.occurrences(material.draft, note.quote)[0]
            quote, prefix, suffix = anchors.make(
                material.draft, start, start + len(note.quote)
            )
            session.add(
                EditorNote(
                    draft_id=draft.id,
                    number=number,
                    kind=note.kind,
                    text=note.text,
                    quote=quote,
                    prefix=prefix,
                    suffix=suffix,
                    your_line=note.your_line,
                    status=drafts.OPEN,
                )
            )
        draft.reviewed_at = func.now()
        await session.flush()
        await session.refresh(draft)
        log.info("editor_notes_saved", notes=len(output.notes))
        return await drafts.detail(session, draft)


async def rewrite(
    session: "AsyncSession",
    user: User,
    draft_uuid: UUID,
    note_uuid: UUID,
    body: dtos.NoteAction,
    config: Settings,
) -> dtos.DraftDetail:
    """Ask for a rewrite of the sentence a note is on. The answer is stored on
    the note as a suggestion; the draft changes only if the author accepts it."""
    from detto.agents.editor import rewrite_prompt

    _model(config)
    draft, material = await _read(session, user, draft_uuid, body.revision, None)
    async with session.begin():
        note = await drafts.own_note(session, draft, note_uuid)
        where = anchors.resolve(draft.body_md, note.quote, note.prefix, note.suffix)
        if where is None:
            raise HTTPException(409, "You’ve changed that passage since.")
        start, end = anchors.sentence_around(draft.body_md, *where)
        note_text = note.text
    quote = draft.body_md[start:end]
    output = await _run(
        rewriter(),
        rewrite_prompt(material, quote, note_text),
        material,
        config,
        "rewrite",
    )
    async with session.begin():
        draft = await drafts.own_draft(session, user, draft_uuid, lock=True)
        drafts.check_revision(draft, body.revision)
        note = await drafts.own_note(session, draft, note_uuid)
        # The note now points at the whole sentence its suggestion replaces.
        note.quote, note.prefix, note.suffix = anchors.make(draft.body_md, start, end)
        note.suggestion = output.text.strip()
        await session.flush()
        return await drafts.detail(session, draft)


async def discard_suggestion(
    session: "AsyncSession", user: User, draft_uuid: UUID, note_uuid: UUID
) -> dtos.DraftDetail:
    async with session.begin():
        draft = await drafts.own_draft(session, user, draft_uuid, lock=True)
        note = await drafts.own_note(session, draft, note_uuid)
        note.suggestion = None
        await session.flush()
        return await drafts.detail(session, draft)
