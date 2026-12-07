"""The editor on a real OpenRouter model, with example text. Run with
`just test-external`; needs OPENROUTER_API_KEY and costs a few cents."""

import os

import pytest

from detto.agents.editor import Material, build_reviewer, review_prompt
from detto.config import Settings
from detto.services import anchors, editor_model

DRAFT = (
    "I keep generating code faster than I can check it. It’s worth noting that "
    "agents made the writing part cheap, which in some sense moves the hard part "
    "to checking. Toyota cut defects by 90% once the line could stop itself.\n\n"
    "So I stopped trying to review everything. Every change has to pass the gate "
    "before it merges. The agent is the new hire."
)


@pytest.mark.external
async def test_a_real_model_returns_anchored_notes_and_follows_rules() -> None:
    key = os.environ.get("OPENROUTER_API_KEY", "")
    if not key:
        pytest.skip("OPENROUTER_API_KEY is not set")
    config = Settings(
        editor_model=os.environ.get("EDITOR_MODEL", "anthropic/claude-sonnet-5.5"),
        openrouter_api_key=key,
    )
    m = Material(
        draft=DRAFT,
        author_notes=["I don't review more code now. I review the gate."],
        rules=["Flag hedges: “it’s worth noting”, “arguably”, “in some sense”."],
    )
    result = await build_reviewer().run(
        review_prompt(m), deps=m, model=editor_model.resolve(config)
    )
    notes = result.output.notes
    assert notes
    assert all(len(anchors.occurrences(DRAFT, n.quote)) == 1 for n in notes)
    assert any("worth noting" in n.quote for n in notes if n.kind == "flag")
