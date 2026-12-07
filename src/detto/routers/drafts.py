"""Drafts, the editor's notes, and tuning the editor. Every route needs a
signed-in User."""

from uuid import UUID

from fastapi import APIRouter, Request

from detto import dtos
from detto.models import EditorRule, EditorSkill, WritingSample
from detto.routers.auth import CurrentUser, Session
from detto.services import drafts, editor, tuning

router = APIRouter(prefix="/api", tags=["drafts"])


@router.get("/drafts")
async def list_drafts(session: Session, user: CurrentUser) -> dtos.DraftList:
    return await drafts.list_drafts(session, user)


@router.post("/drafts", status_code=201)
async def create_draft(
    body: dtos.DraftCreate, session: Session, user: CurrentUser
) -> dtos.DraftDetail:
    return await drafts.create_draft(session, user, body)


@router.get("/drafts/{draft_id}")
async def get_draft(
    draft_id: UUID, session: Session, user: CurrentUser
) -> dtos.DraftDetail:
    return await drafts.get_draft(session, user, draft_id)


@router.put("/drafts/{draft_id}")
async def save_draft(
    draft_id: UUID, body: dtos.DraftSave, session: Session, user: CurrentUser
) -> dtos.DraftDetail:
    return await drafts.save_draft(session, user, draft_id, body)


@router.delete("/drafts/{draft_id}", status_code=204)
async def delete_draft(draft_id: UUID, session: Session, user: CurrentUser) -> None:
    await drafts.delete_draft(session, user, draft_id)


@router.post("/drafts/{draft_id}/review")
async def review(
    draft_id: UUID,
    body: dtos.ReviewRequest,
    request: Request,
    session: Session,
    user: CurrentUser,
) -> dtos.DraftDetail:
    return await editor.review(
        session, user, draft_id, body, request.app.state.settings
    )


@router.post("/drafts/{draft_id}/notes/{note_id}/rewrite")
async def rewrite(
    draft_id: UUID,
    note_id: UUID,
    body: dtos.NoteAction,
    request: Request,
    session: Session,
    user: CurrentUser,
) -> dtos.DraftDetail:
    return await editor.rewrite(
        session, user, draft_id, note_id, body, request.app.state.settings
    )


@router.delete("/drafts/{draft_id}/notes/{note_id}/rewrite")
async def discard_suggestion(
    draft_id: UUID, note_id: UUID, session: Session, user: CurrentUser
) -> dtos.DraftDetail:
    return await editor.discard_suggestion(session, user, draft_id, note_id)


@router.post("/drafts/{draft_id}/notes/{note_id}/accept")
async def accept_note(
    draft_id: UUID,
    note_id: UUID,
    body: dtos.NoteAction,
    session: Session,
    user: CurrentUser,
) -> dtos.DraftDetail:
    return await drafts.accept_note(session, user, draft_id, note_id, body)


@router.post("/drafts/{draft_id}/notes/{note_id}/dismiss")
async def dismiss_note(
    draft_id: UUID, note_id: UUID, session: Session, user: CurrentUser
) -> dtos.DraftDetail:
    return await drafts.dismiss_note(session, user, draft_id, note_id)


# Tuning -----------------------------------------------------------------------


@router.get("/editor")
async def editor_settings(
    request: Request, session: Session, user: CurrentUser
) -> dtos.EditorSettings:
    return await tuning.settings_for(session, user, request.app.state.settings)


@router.put("/editor/instructions", status_code=204)
async def set_instructions(
    body: dtos.InstructionsIn, session: Session, user: CurrentUser
) -> None:
    await tuning.set_instructions(session, user, body)


@router.post("/editor/rules", status_code=201)
async def add_rule(
    body: dtos.EditorRuleIn, session: Session, user: CurrentUser
) -> dtos.EditorRuleOut:
    return await tuning.add_rule(session, user, body)


@router.patch("/editor/rules/{rule_id}")
async def edit_rule(
    rule_id: UUID, body: dtos.EditorRulePatch, session: Session, user: CurrentUser
) -> dtos.EditorRuleOut:
    return await tuning.edit_rule(session, user, rule_id, body)


@router.delete("/editor/rules/{rule_id}", status_code=204)
async def delete_rule(rule_id: UUID, session: Session, user: CurrentUser) -> None:
    await tuning.delete(session, user, EditorRule, rule_id)


@router.post("/editor/samples", status_code=201)
async def add_sample(
    body: dtos.SampleIn, session: Session, user: CurrentUser
) -> dtos.SampleOut:
    return await tuning.add_sample(session, user, body)


@router.delete("/editor/samples/{sample_id}", status_code=204)
async def delete_sample(sample_id: UUID, session: Session, user: CurrentUser) -> None:
    await tuning.delete(session, user, WritingSample, sample_id)


@router.post("/editor/skills", status_code=201)
async def add_skill(
    body: dtos.SkillIn, session: Session, user: CurrentUser
) -> dtos.SkillOut:
    return await tuning.add_skill(session, user, body)


@router.put("/editor/skills/{skill_id}")
async def edit_skill(
    skill_id: UUID, body: dtos.SkillIn, session: Session, user: CurrentUser
) -> dtos.SkillOut:
    return await tuning.edit_skill(session, user, skill_id, body)


@router.delete("/editor/skills/{skill_id}", status_code=204)
async def delete_skill(skill_id: UUID, session: Session, user: CurrentUser) -> None:
    await tuning.delete(session, user, EditorSkill, skill_id)
