"""Ideas and the captures filed under them. Every query is scoped to one User."""

from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from detto import dtos
from detto.models import Capture, Idea, User


def capture_out(capture: Capture, idea_uuid: UUID | None) -> dtos.CaptureOut:
    return dtos.CaptureOut(
        id=capture.uuid,
        body_md=capture.body_md,
        idea_id=idea_uuid,
        created_at=capture.created_at,
    )


async def list_ideas(session: AsyncSession, user: User) -> dtos.IdeaList:
    counts = (
        select(
            Capture.idea_id,
            func.count().label("n"),
            func.max(Capture.created_at).label("last"),
        )
        .where(Capture.user_id == user.id)
        .group_by(Capture.idea_id)
        .subquery()
    )
    async with session.begin():
        rows = (
            await session.execute(
                select(Idea, counts.c.n, counts.c.last)
                .outerjoin(counts, counts.c.idea_id == Idea.id)
                .where(Idea.user_id == user.id)
                .order_by(Idea.updated_at.desc(), Idea.id.desc())
            )
        ).all()
        unfiled = await session.scalar(
            select(func.count()).where(
                Capture.user_id == user.id, Capture.idea_id.is_(None)
            )
        )
    return dtos.IdeaList(
        ideas=[
            dtos.IdeaSummary(
                id=idea.uuid,
                title=idea.title,
                summary_md=idea.summary_md,
                capture_count=n or 0,
                last_capture_at=last,
                updated_at=idea.updated_at,
            )
            for idea, n, last in rows
        ],
        unfiled_count=unfiled or 0,
    )


async def own_idea(session: AsyncSession, user: User, idea_uuid: UUID) -> Idea:
    """The User's idea, or 404: another person's idea looks the same as none."""
    idea = await session.scalar(
        select(Idea).where(Idea.uuid == idea_uuid, Idea.user_id == user.id)
    )
    if idea is None:
        raise HTTPException(404, "Idea not found.")
    return idea


async def get_idea(
    session: AsyncSession, user: User, idea_uuid: UUID
) -> dtos.IdeaDetail:
    async with session.begin():
        idea = await own_idea(session, user, idea_uuid)
        captures = (
            await session.scalars(
                select(Capture)
                .where(Capture.idea_id == idea.id)
                .order_by(Capture.created_at.desc(), Capture.id.desc())
            )
        ).all()
    return dtos.IdeaDetail(
        id=idea.uuid,
        title=idea.title,
        summary_md=idea.summary_md,
        capture_count=len(captures),
        last_capture_at=captures[0].created_at if captures else None,
        updated_at=idea.updated_at,
        captures=[capture_out(c, idea.uuid) for c in captures],
    )


async def create_idea(
    session: AsyncSession, user: User, title: str
) -> dtos.IdeaSummary:
    async with session.begin():
        idea = Idea(user_id=user.id, title=title, summary_md="")
        session.add(idea)
        await session.flush()
        await session.refresh(idea)
    return dtos.IdeaSummary(
        id=idea.uuid,
        title=idea.title,
        summary_md=idea.summary_md,
        capture_count=0,
        last_capture_at=None,
        updated_at=idea.updated_at,
    )


async def target_idea(
    session: AsyncSession,
    user: User,
    idea_uuid: UUID | None,
    new_title: str | None,
) -> Idea | None:
    """The idea a capture is filed under: an existing one, a new one, or none."""
    if idea_uuid is not None and new_title is not None:
        raise HTTPException(422, "Choose an idea or name a new one, not both.")
    if new_title is not None:
        idea = Idea(user_id=user.id, title=new_title, summary_md="")
        session.add(idea)
        await session.flush()
        return idea
    if idea_uuid is not None:
        return await own_idea(session, user, idea_uuid)
    return None


async def touch(session: AsyncSession, idea: Idea | None) -> None:
    """Move an idea to the top of the list when something is filed under it."""
    if idea is not None:
        idea.updated_at = func.now()
        await session.flush()


async def create_capture(
    session: AsyncSession, user: User, body: dtos.CaptureCreate
) -> dtos.CaptureOut:
    async with session.begin():
        idea = await target_idea(session, user, body.idea_id, body.new_idea_title)
        capture = Capture(
            user_id=user.id,
            idea_id=idea.id if idea else None,
            body_md=body.body_md,
        )
        session.add(capture)
        await touch(session, idea)
        await session.flush()
        await session.refresh(capture)
    return capture_out(capture, idea.uuid if idea else None)


async def list_unfiled(session: AsyncSession, user: User) -> dtos.CaptureList:
    async with session.begin():
        captures = (
            await session.scalars(
                select(Capture)
                .where(Capture.user_id == user.id, Capture.idea_id.is_(None))
                .order_by(Capture.created_at.desc(), Capture.id.desc())
            )
        ).all()
    return dtos.CaptureList(captures=[capture_out(c, None) for c in captures])


async def file_capture(
    session: AsyncSession, user: User, capture_uuid: UUID, body: dtos.CaptureFile
) -> dtos.CaptureOut:
    """File a capture under an idea, or unfile it. Its text never changes."""
    async with session.begin():
        capture = await session.scalar(
            select(Capture).where(
                Capture.uuid == capture_uuid, Capture.user_id == user.id
            )
        )
        if capture is None:
            raise HTTPException(404, "Note not found.")
        idea = await target_idea(session, user, body.idea_id, body.new_idea_title)
        capture.idea_id = idea.id if idea else None
        await touch(session, idea)
    return capture_out(capture, idea.uuid if idea else None)
