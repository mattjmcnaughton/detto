"""Pydantic request and response models for the API."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, StringConstraints

Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)
]
Body = Annotated[str, StringConstraints(min_length=1, max_length=100_000)]


class IdeaSummary(BaseModel):
    id: UUID
    title: str
    summary_md: str
    capture_count: int
    last_capture_at: datetime | None
    updated_at: datetime


class CaptureOut(BaseModel):
    id: UUID
    body_md: str
    idea_id: UUID | None
    created_at: datetime


class IdeaDetail(IdeaSummary):
    captures: list[CaptureOut]


class IdeaList(BaseModel):
    ideas: list[IdeaSummary]
    unfiled_count: int


class IdeaCreate(BaseModel):
    title: Title


class CaptureCreate(BaseModel):
    """A note. Filing is optional: give an existing idea, a new idea's title, or
    neither to leave it unfiled."""

    body_md: Body
    idea_id: UUID | None = None
    new_idea_title: Title | None = None


class CaptureFile(BaseModel):
    idea_id: UUID | None = None
    new_idea_title: Title | None = None


class CaptureList(BaseModel):
    captures: list[CaptureOut]
