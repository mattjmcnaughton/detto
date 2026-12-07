"""Where each character of a draft came from: typed, said or ai.

Provenance is kept as runs `[start, end, source]` that cover the text with no
gaps. The server owns it: a save from the editor box only ever adds "typed"
text, and "said" or "ai" text enters only through the server paths that insert
it (starting a draft from notes, accepting a note). Retyping AI text turns the
retyped words into typed text; the rest of the passage stays marked.
"""

import re
from difflib import SequenceMatcher

TYPED, SAID, AI = "typed", "said", "ai"
SOURCES = (TYPED, SAID, AI)
_TOKEN = re.compile(r"\s+|\w+|[^\w\s]")
_WORD = re.compile(r"\w+")

Runs = list[list]


def expand(runs: Runs, length: int) -> list[str]:
    """One source per character; any gap (there should be none) reads as typed."""
    sources = [TYPED] * length
    for start, end, source in runs:
        sources[start:end] = [source] * (min(end, length) - start)
    return sources[:length]


def compress(sources: list[str]) -> Runs:
    runs: Runs = []
    for i, source in enumerate(sources):
        if runs and runs[-1][2] == source:
            runs[-1][1] = i + 1
        else:
            runs.append([i, i + 1, source])
    return runs


def uniform(text: str, source: str) -> Runs:
    return [[0, len(text), source]] if text else []


def concat(*parts: tuple[str, str]) -> tuple[str, Runs]:
    """Join (text, source) pieces into one text and its runs."""
    sources: list[str] = []
    for text, source in parts:
        sources += [source] * len(text)
    return "".join(text for text, _ in parts), compress(sources)


def _edge(text: str, i: int) -> bool:
    """Whether i falls between words: at an end or next to whitespace."""
    return i in (0, len(text)) or text[i - 1].isspace() or text[i].isspace()


def remap(old: str, new: str, runs: Runs) -> Runs:
    """Runs for `new` after the author changed `old` to it in the editor box.

    Text that survives keeps its source; every inserted or changed word is
    typed. The changed middle is diffed word by word after trimming the shared
    start and end, so an autosave of one edit costs little on a long draft.
    """
    if old == new:
        return runs
    sources = expand(runs, len(old))
    limit = min(len(old), len(new))
    head = 0
    while head < limit and old[head] == new[head]:
        head += 1
    # Trim only at whitespace in both texts: "AI wrote" to "I wrote" retypes
    # the word "I", and a shared final "." is not a kept sentence.
    while head > 0 and not (_edge(old, head) and _edge(new, head)):
        head -= 1
    tail = 0
    while tail < limit - head and old[-1 - tail] == new[-1 - tail]:
        tail += 1
    while tail > 0 and not (
        _edge(old, len(old) - tail) and _edge(new, len(new) - tail)
    ):
        tail -= 1
    # Short shared ends go through the diff, where the rule below judges them.
    if len(_WORD.findall(old[:head])) < 2:
        head = 0
    if len(_WORD.findall(old[len(old) - tail :])) < 2:
        tail = 0
    old_mid, new_mid = old[head : len(old) - tail], new[head : len(new) - tail]
    old_tokens, new_tokens = _TOKEN.findall(old_mid), _TOKEN.findall(new_mid)
    old_at = [0]
    for token in old_tokens:
        old_at.append(old_at[-1] + len(token))
    out = sources[:head]
    ops = SequenceMatcher(None, old_tokens, new_tokens, autojunk=False).get_opcodes()
    removed = [tag in ("replace", "delete") for tag, *_ in ops]
    for k, (tag, i1, i2, j1, j2) in enumerate(ops):
        if tag != "equal":
            out += [TYPED] * sum(len(t) for t in new_tokens[j1:j2])
            continue
        # Next to text the author removed, a lone shared word or a "." is a
        # coincidence, not text they kept: keep a match there only with two
        # or more words, and only from its first word, so a "." borrowed from
        # a replaced sentence does not carry that sentence's source.
        before = k > 0 and removed[k - 1]
        after = k + 1 < len(ops) and removed[k + 1]
        words = [n for n, t in enumerate(old_tokens[i1:i2]) if _WORD.fullmatch(t)]
        if (before or after) and len(words) < 2:
            out += [TYPED] * (old_at[i2] - old_at[i1])
            continue
        first = words[0] if before and words else 0
        out += [TYPED] * (old_at[i1 + first] - old_at[i1])
        out += sources[head + old_at[i1 + first] : head + old_at[i2]]
    out += sources[len(old) - tail :]
    return compress(out)


def replace(
    body: str, runs: Runs, start: int, end: int, text: str, source: str
) -> tuple[str, Runs]:
    """Replace body[start:end] with text from source."""
    sources = expand(runs, len(body))
    sources[start:end] = [source] * len(text)
    return body[:start] + text + body[end:], compress(sources)
