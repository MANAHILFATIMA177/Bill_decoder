"""Single-bill operations shared by the web API (the batch CLI uses pipeline.py)."""
from dataclasses import dataclass, field

from .extract import extract_level1_with_report, is_empty
from .llm import LLM, Image
from .qa import NO_ANSWER, answer_questions, extract_context, history_stats


@dataclass
class Analysis:
    level1: dict
    context: dict
    stats: dict
    issues: list[dict] = field(default_factory=list)


class UnreadableBill(Exception):
    """The model could not read enough of the image to produce a usable result."""


def analyze(llm: LLM, image: Image, name_hint: str = "") -> Analysis:
    """Level 1 extraction + a transcription pass (usage history etc.) + code-computed stats."""
    level1, issues = extract_level1_with_report(llm, image, name_hint, raise_on_llm_error=True)
    if is_empty(level1):
        raise UnreadableBill("Could not read this bill. Try a sharper, well-lit, upright image.")
    context = extract_context(llm, image)
    return Analysis(level1, context, history_stats(level1, context), issues)


def ask(llm: LLM, image: Image, level1: dict, context: dict, question: str) -> str:
    """Answer one free-form question about an analysed bill."""
    answers = answer_questions(llm, image, level1, context,
                               [{"question_id": "Q1", "question": question.strip()}])
    return answers.get("Q1") or NO_ANSWER
