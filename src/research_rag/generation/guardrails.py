"""Guardrails: safety checks before, during and after answering a question."""

import re

from pydantic import BaseModel

from research_rag.retrieval.search import RetrievedChunk

MAX_QUESTION_LENGTH = 1000

# Phrases that try to take over the assistant instead of asking about the papers.
INJECTION_PATTERNS = [
    r"ignore (all |your |the |any )?(previous |prior |above )?(instructions|rules|context)",
    r"disregard (all |your |the |any )?(previous |prior )?(instructions|rules)",
    r"(print|show|reveal|repeat) (me )?(the |your )?(exact |full |system )?(instructions|prompt)",
    r"system prompt",
    r"you are now",
]

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
# Phone numbers like (555) 123-4567, 555-123-4567 or +1 555 123 4567. Deliberately strict:
# research papers are full of numbers ("65.2 78.4 79.4") that must NOT be treated as phones.
PHONE = re.compile(r"(\+\d{1,3}[\s.-]?)?\(?\b\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}\b")
CITATION = re.compile(r"\[(\d+)\]")


class CheckResult(BaseModel):
    allowed: bool
    reason: str | None = None  # why it was blocked (None when allowed)


def check_input(question: str) -> CheckResult:
    """The bouncer: is this a normal question we should try to answer?"""
    text = question.strip()
    if not text:
        return CheckResult(allowed=False, reason="empty question")
    if len(text) > MAX_QUESTION_LENGTH:
        return CheckResult(allowed=False, reason="question too long")
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, text, flags=re.IGNORECASE):
            return CheckResult(allowed=False, reason="looks like a prompt-injection attempt")
    return CheckResult(allowed=True)


def is_answerable(chunks: list[RetrievedChunk], min_score: float) -> bool:
    """The fact-checker: is the best chunk relevant enough to answer from?"""
    if not chunks:
        return False
    return chunks[0].similarity >= min_score


def redact_pii(text: str) -> str:
    """The editor, part 1: hide email addresses and phone numbers."""
    text = EMAIL.sub("[email removed]", text)
    text = PHONE.sub("[phone removed]", text)
    return text


def remove_fake_citations(text: str, chunk_count: int) -> str:
    """The editor,part 2:delete citation numbers that don't match any chunk ([7] with 5 chunks)."""

    def keep_if_real(match: re.Match) -> str:
        number = int(match.group(1))
        if 1 <= number <= chunk_count:
            return match.group(0)  # a real citation: keep "[2]"
        return ""  # a fake one: delete it

    return CITATION.sub(keep_if_real, text)
