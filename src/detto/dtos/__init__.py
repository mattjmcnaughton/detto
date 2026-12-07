"""Pydantic request and response models for the API."""

from datetime import datetime
from typing import Annotated, Literal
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


# Drafts and the editor --------------------------------------------------------

Source = Literal["typed", "said", "ai"]
NoteKind = Literal["flag", "question", "keep", "your_words"]
Short = Annotated[str, StringConstraints(max_length=500)]


class Span(BaseModel):
    start: int
    end: int
    source: Source


class DraftSummary(BaseModel):
    id: UUID
    title: str
    idea_id: UUID | None
    words: int
    ai_chars: int
    reviewed: bool
    updated_at: datetime


class NoteOut(BaseModel):
    """A margin note. start and end locate its quote in the current body, or
    are null once the author has rewritten the quoted text."""

    id: UUID
    number: int
    kind: NoteKind
    text: str
    quote: str
    your_line: str | None
    suggestion: str | None
    start: int | None
    end: int | None


class DraftDetail(DraftSummary):
    body_md: str
    spans: list[Span]
    revision: int
    notes: list[NoteOut]


class DraftList(BaseModel):
    drafts: list[DraftSummary]


class DraftCreate(BaseModel):
    """A new draft: blank, or started from an idea's notes as the author's
    said text (all of them, or the ones listed, in the order given)."""

    title: Title
    idea_id: UUID | None = None
    capture_ids: list[UUID] | None = None


class DraftSave(BaseModel):
    title: Title
    body_md: Annotated[str, StringConstraints(max_length=200_000)]
    revision: int


class ReviewRequest(BaseModel):
    revision: int
    skill_id: UUID | None = None


class NoteAction(BaseModel):
    revision: int


class EditorRuleOut(BaseModel):
    id: UUID | None
    text: str
    enabled: bool
    locked: bool


RuleText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
]


class EditorRuleIn(BaseModel):
    text: RuleText


class EditorRulePatch(BaseModel):
    text: RuleText | None = None
    enabled: bool | None = None


class SampleOut(BaseModel):
    id: UUID
    title: str
    body: str
    why: str


class SampleIn(BaseModel):
    title: Title
    body: Annotated[str, StringConstraints(min_length=1, max_length=50_000)]
    why: Short = ""


class SkillOut(BaseModel):
    id: UUID
    name: str
    description: str
    instructions: str


class SkillIn(BaseModel):
    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)
    ]
    description: Annotated[str, StringConstraints(max_length=300)] = ""
    instructions: Annotated[str, StringConstraints(min_length=1, max_length=20_000)]


class InstructionsIn(BaseModel):
    instructions_md: Annotated[str, StringConstraints(max_length=20_000)]


class EditorSettings(BaseModel):
    """Everything the editor reads, plus whether it can run and on what."""

    available: bool
    model: str
    instructions_md: str
    rules: list[EditorRuleOut]
    samples: list[SampleOut]
    skills: list[SkillOut]
