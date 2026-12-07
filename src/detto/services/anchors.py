"""Text-quote anchors: a note points at a quote plus the text just before and
after it, so it finds its place again after the author edits elsewhere.

Matching ignores the difference between curly and straight quotes and between a
no-break and a plain space, because models and phone keyboards disagree about
them. The mapping keeps every character's position, so offsets found in the
folded text are offsets in the real text.
"""

CONTEXT = 32
_FOLD = str.maketrans({"‘": "'", "’": "'", "‛": "'", "“": '"', "”": '"', "\xa0": " "})


def fold(text: str) -> str:
    return text.translate(_FOLD)


def occurrences(body: str, quote: str) -> list[int]:
    """Every start offset of quote in body, ignoring quote-mark style."""
    haystack, needle = fold(body), fold(quote)
    if not needle:
        return []
    found, at = [], haystack.find(needle)
    while at != -1:
        found.append(at)
        at = haystack.find(needle, at + 1)
    return found


def make(body: str, start: int, end: int) -> tuple[str, str, str]:
    """The anchor for body[start:end]: (quote, prefix, suffix)."""
    return (
        body[start:end],
        body[max(0, start - CONTEXT) : start],
        body[end : end + CONTEXT],
    )


_ENDS = ".!?\n"


def sentence_around(body: str, start: int, end: int) -> tuple[int, int]:
    """The whole sentence or sentences that body[start:end] sits in."""
    while start > 0 and not (
        body[start - 1] == "\n"
        or (body[start - 1].isspace() and start > 1 and body[start - 2] in _ENDS)
    ):
        start -= 1
    while start < end and body[start].isspace():
        start += 1
    while end < len(body) and body[end - 1] not in _ENDS and body[end] != "\n":
        end += 1
    # Keep a closing quote or bracket with its sentence.
    while end < len(body) and body[end] in "\"'”’)]*_":
        end += 1
    return start, end


def _shared_tail(a: str, b: str) -> int:
    n = 0
    while n < min(len(a), len(b)) and a[-1 - n] == b[-1 - n]:
        n += 1
    return n


def _shared_head(a: str, b: str) -> int:
    n = 0
    while n < min(len(a), len(b)) and a[n] == b[n]:
        n += 1
    return n


def resolve(body: str, quote: str, prefix: str, suffix: str) -> tuple[int, int] | None:
    """Where the anchor sits in body now, or None once its quote is gone.

    When the quote appears more than once, the occurrence whose surroundings
    best match the saved prefix and suffix wins; ties go to the first.
    """
    folded, fprefix, fsuffix = fold(body), fold(prefix), fold(suffix)
    best, best_score = None, -1
    for start in occurrences(body, quote):
        end = start + len(quote)
        score = _shared_tail(folded[:start], fprefix) + _shared_head(
            folded[end:], fsuffix
        )
        if score > best_score:
            best, best_score = (start, end), score
    return best
