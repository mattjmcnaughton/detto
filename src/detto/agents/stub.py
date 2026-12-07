"""The deterministic stand-in editor (EDITOR_MODEL=stub), for tests and local
development. Nothing leaves Detto.

The reviewer flags the hedges and unsourced numbers it finds, asks about the
first sentence, keeps the last one, and offers the first sentence of the
author's notes against the draft's first sentence. The rewriter returns the
quote without its hedges.
"""

import re

from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    ToolCallPart,
    UserPromptPart,
)
from pydantic_ai.models.function import AgentInfo, FunctionModel

HEDGES = ("It’s worth noting that ", "It's worth noting that ", "in some sense, ")
_SENTENCE = re.compile(r"[^.!?\n]+[.!?]")
_NUMBER = re.compile(r"[^.!?\n]*\d+%?[^.!?\n]*[.!?]?")


def _block(text: str, name: str) -> str:
    match = re.search(rf"<{name}[^>]*>\n(.*?)\n</{name}>", text, re.S)
    return match.group(1) if match else ""


def _prompt(messages: list[ModelMessage]) -> str:
    return "".join(
        str(part.content)
        for message in messages
        if isinstance(message, ModelRequest)
        for part in message.parts
        if isinstance(part, UserPromptPart)
    )


def _review(draft: str, author_notes: str) -> list[dict]:
    notes: list[dict] = []
    for hedge in HEDGES:
        if hedge in draft:
            text = "Hedge. The sentence stands without it."
            notes.append({"kind": "flag", "quote": hedge.strip(), "text": text})
    number = _NUMBER.search(draft)
    if number:
        digits = re.search(r"\S*\d+%?", number.group(0))
        if digits:
            text = "No source. Cite it, or say what you actually know."
            notes.append({"kind": "flag", "quote": digits.group(0), "text": text})
    sentences = [s.strip() for s in _SENTENCE.findall(draft) if s.strip()]
    if sentences:
        notes.append(
            {
                "kind": "question",
                "quote": sentences[0],
                "text": "What does a reader new to this need first?",
            }
        )
        first_note = _SENTENCE.search(author_notes)
        if first_note and first_note.group(0).strip() != sentences[0]:
            notes.append(
                {
                    "kind": "your_words",
                    "quote": sentences[0],
                    "text": "You said this more plainly in a note:",
                    "your_line": first_note.group(0).strip(),
                }
            )
    if len(sentences) > 1:
        text = "Strongest line in the draft. Consider ending on it."
        notes.append({"kind": "keep", "quote": sentences[-1], "text": text})
    # Drop a quote that is not unique, as the real editor is told to.
    return [n for n in notes if draft.count(n["quote"]) == 1]


def _respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    prompt = _prompt(messages)
    tool = info.output_tools[0]
    if "<quote>" in prompt:
        quote = _block(prompt, "quote")
        for hedge in HEDGES:
            quote = quote.replace(hedge, "")
        text = quote[:1].upper() + quote[1:]
        return ModelResponse(parts=[ToolCallPart(tool.name, {"text": text})])
    notes = _review(_block(prompt, "draft"), _block(prompt, "author_notes"))
    return ModelResponse(parts=[ToolCallPart(tool.name, {"notes": notes})])


def build_stub_model() -> FunctionModel:
    return FunctionModel(_respond, model_name="stub")
