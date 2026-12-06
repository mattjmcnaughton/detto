"""Ideas and captures API. Every route needs a signed-in User."""

from uuid import UUID

from fastapi import APIRouter

from detto import dtos
from detto.routers.auth import CurrentUser, Session
from detto.services import ideas

router = APIRouter(prefix="/api", tags=["ideas"])


@router.get("/ideas")
async def list_ideas(session: Session, user: CurrentUser) -> dtos.IdeaList:
    return await ideas.list_ideas(session, user)


@router.post("/ideas", status_code=201)
async def create_idea(
    body: dtos.IdeaCreate, session: Session, user: CurrentUser
) -> dtos.IdeaSummary:
    return await ideas.create_idea(session, user, body.title)


@router.get("/ideas/{idea_id}")
async def get_idea(
    idea_id: UUID, session: Session, user: CurrentUser
) -> dtos.IdeaDetail:
    return await ideas.get_idea(session, user, idea_id)


@router.get("/captures/unfiled")
async def list_unfiled(session: Session, user: CurrentUser) -> dtos.CaptureList:
    return await ideas.list_unfiled(session, user)


@router.post("/captures", status_code=201)
async def create_capture(
    body: dtos.CaptureCreate, session: Session, user: CurrentUser
) -> dtos.CaptureOut:
    return await ideas.create_capture(session, user, body)


@router.patch("/captures/{capture_id}")
async def file_capture(
    capture_id: UUID, body: dtos.CaptureFile, session: Session, user: CurrentUser
) -> dtos.CaptureOut:
    return await ideas.file_capture(session, user, capture_id, body)
