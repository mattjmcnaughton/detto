"""Tuning the editor: the author's instructions (their AGENTS.md for the editor),
writing rules, samples and skills. Every query is scoped to one User.

The two locked rules live in code (agents/editor.py), not in the database, so no
request can switch them off. A User's first visit adds the prototype's default
rules and skills, which they can then edit or remove.
"""

from typing import TYPE_CHECKING, Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select

from detto import dtos
from detto.agents.editor import LOCKED_RULES, Material
from detto.config import Settings
from detto.models import EditorProfile, EditorRule, EditorSkill, User, WritingSample
from detto.services import editor_model

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

DEFAULT_RULES = (
    "Flag hedges: “it’s worth noting”, “arguably”, “in some sense”.",
    "Flag any number without a source.",
    "First person singular. Flag “we” unless there is a real we.",
    "One em dash per paragraph at most.",
    "Short posts lead with the claim. No hashtags.",
)
DEFAULT_SKILLS = (
    (
        "blog-post",
        "Before a blog review.",
        "Read the draft as a post for mattjmcnaughton.com. Check that the opening "
        "states the claim, that each section earns its place, and that the ending "
        "lands. Flag anything a reader outside my projects would not follow.",
    ),
    (
        "fact-check",
        "When I want every claim checked.",
        "Flag every claim a reader could doubt: numbers, dates, quotes, and "
        "statements about other people or companies. For each, say what would "
        "back it. Do not judge style on this pass.",
    ),
    (
        "cut-20",
        "When the draft is too long.",
        "Mark what could go to make the draft a fifth shorter: repeats, "
        "throat-clearing, and examples that make the same point twice. Marks "
        "only; say why each could go.",
    ),
)


async def _seed(session: "AsyncSession", user: User) -> EditorProfile:
    profile = await session.get(EditorProfile, user.id)
    if profile is None:
        profile = EditorProfile(user_id=user.id, instructions_md="")
        session.add(profile)
        session.add_all(EditorRule(user_id=user.id, text=t) for t in DEFAULT_RULES)
        session.add_all(
            EditorSkill(user_id=user.id, name=n, description=d, instructions=i)
            for n, d, i in DEFAULT_SKILLS
        )
        await session.flush()
    return profile


async def _all(session: "AsyncSession", model: Any, user: User) -> list:
    return list(
        (
            await session.scalars(
                select(model).where(model.user_id == user.id).order_by(model.id)
            )
        ).all()
    )


async def settings_for(
    session: "AsyncSession", user: User, config: Settings
) -> dtos.EditorSettings:
    async with session.begin():
        profile = await _seed(session, user)
        rules = await _all(session, EditorRule, user)
        samples = await _all(session, WritingSample, user)
        skills = await _all(session, EditorSkill, user)
    return dtos.EditorSettings(
        available=bool(editor_model.label(config)),
        model=editor_model.label(config),
        instructions_md=profile.instructions_md,
        rules=[
            *(
                dtos.EditorRuleOut(id=None, text=t, enabled=True, locked=True)
                for t in LOCKED_RULES
            ),
            *(
                dtos.EditorRuleOut(
                    id=r.uuid, text=r.text, enabled=r.enabled, locked=False
                )
                for r in rules
            ),
        ],
        samples=[sample_out(s) for s in samples],
        skills=[skill_out(s) for s in skills],
    )


async def material(
    session: "AsyncSession", user: User, skill_uuid: UUID | None
) -> Material:
    """What the editor reads besides the draft: enabled rules, samples, the
    author's instructions and the chosen skill. Runs inside a transaction."""
    profile = await _seed(session, user)
    rules = await _all(session, EditorRule, user)
    samples = await _all(session, WritingSample, user)
    skill = None
    if skill_uuid is not None:
        found = await _own(session, EditorSkill, user, skill_uuid, "Skill")
        skill = (found.name, found.instructions)
    return Material(
        draft="",
        rules=[r.text for r in rules if r.enabled],
        samples=[(s.title, s.body, s.why) for s in samples],
        instructions=profile.instructions_md,
        skill=skill,
    )


async def _own(session: "AsyncSession", model: Any, user: User, uuid: UUID, what: str):
    row = await session.scalar(
        select(model).where(model.uuid == uuid, model.user_id == user.id)
    )
    if row is None:
        raise HTTPException(404, f"{what} not found.")
    return row


def sample_out(s: WritingSample) -> dtos.SampleOut:
    return dtos.SampleOut(id=s.uuid, title=s.title, body=s.body, why=s.why)


def skill_out(s: EditorSkill) -> dtos.SkillOut:
    return dtos.SkillOut(
        id=s.uuid, name=s.name, description=s.description, instructions=s.instructions
    )


async def set_instructions(
    session: "AsyncSession", user: User, body: dtos.InstructionsIn
) -> None:
    async with session.begin():
        profile = await _seed(session, user)
        profile.instructions_md = body.instructions_md


async def add_rule(
    session: "AsyncSession", user: User, body: dtos.EditorRuleIn
) -> dtos.EditorRuleOut:
    async with session.begin():
        await _seed(session, user)
        rule = EditorRule(user_id=user.id, text=body.text, enabled=True)
        session.add(rule)
        await session.flush()
    return dtos.EditorRuleOut(id=rule.uuid, text=rule.text, enabled=True, locked=False)


async def edit_rule(
    session: "AsyncSession", user: User, uuid: UUID, body: dtos.EditorRulePatch
) -> dtos.EditorRuleOut:
    async with session.begin():
        rule = await _own(session, EditorRule, user, uuid, "Rule")
        if body.text is not None:
            rule.text = body.text
        if body.enabled is not None:
            rule.enabled = body.enabled
    return dtos.EditorRuleOut(
        id=rule.uuid, text=rule.text, enabled=rule.enabled, locked=False
    )


async def delete(session: "AsyncSession", user: User, model: Any, uuid: UUID) -> None:
    what = {EditorRule: "Rule", WritingSample: "Sample", EditorSkill: "Skill"}[model]
    async with session.begin():
        await session.delete(await _own(session, model, user, uuid, what))


async def add_sample(
    session: "AsyncSession", user: User, body: dtos.SampleIn
) -> dtos.SampleOut:
    async with session.begin():
        sample = WritingSample(
            user_id=user.id, title=body.title, body=body.body, why=body.why
        )
        session.add(sample)
        await session.flush()
    return sample_out(sample)


async def add_skill(
    session: "AsyncSession", user: User, body: dtos.SkillIn
) -> dtos.SkillOut:
    async with session.begin():
        await _seed(session, user)
        skill = EditorSkill(
            user_id=user.id,
            name=body.name,
            description=body.description,
            instructions=body.instructions,
        )
        session.add(skill)
        await session.flush()
    return skill_out(skill)


async def edit_skill(
    session: "AsyncSession", user: User, uuid: UUID, body: dtos.SkillIn
) -> dtos.SkillOut:
    async with session.begin():
        skill = await _own(session, EditorSkill, user, uuid, "Skill")
        skill.name, skill.description = body.name, body.description
        skill.instructions = body.instructions
    return skill_out(skill)
