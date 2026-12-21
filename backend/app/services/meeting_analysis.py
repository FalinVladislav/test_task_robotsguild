import logging
import re
import unicodedata
from collections.abc import Awaitable, Callable

from app.core.errors import AnalysisError, invalid_result
from app.schemas.ai_response import ModelResult, ModelTask
from app.schemas.meeting import MeetingResult, Task

logger = logging.getLogger("uvicorn.error")

# Accept typographic equivalents and harmless wrapping punctuation. Interior
# words, numbers, negations and dates must still match a contiguous source span.
TYPOGRAPHY = str.maketrans({"«": '"', "»": '"', "“": '"', "”": '"', "„": '"', "‘": "'", "’": "'", "–": "-", "—": "-", "−": "-"})
QUOTE_EDGES = "\"'.,!?;:"


def normalized(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value).translate(TYPOGRAPHY).split())


def source_span(value: str, original: str, *, quote: bool = False) -> str | None:
    term = normalized(value)
    if quote:
        term = term.strip(QUOTE_EDGES + " ")
    if not term or not any(char.isalnum() for char in term):
        return None
    pattern = r"(?<!\w)" + re.escape(term) + r"(?!\w)"
    match = re.search(pattern, original, flags=re.IGNORECASE)
    return match.group() if match else None


def confirmed(value: str, evidence: list[str]) -> bool:
    return any(source_span(value, fragment) is not None for fragment in evidence)


def action_scope(fragment: str, action: str, other_actions: list[str]) -> str:
    clauses = re.split(r"(?<=[.!?;])\s+", fragment)
    scope = next((clause for clause in clauses if source_span(action, clause, quote=True)), fragment)
    if any(source_span(other, scope, quote=True) for other in other_actions):
        # A broad quote may include another assignment after a comma.
        for clause in re.split(r",\s*", scope):
            if source_span(action, clause, quote=True) and not any(
                source_span(other, clause, quote=True) for other in other_actions
            ):
                return clause
        # When the actions cannot be separated safely, only the action text
        # can support fields in that task.
        return action
    return scope


def verified_action(task: ModelTask, original: str, other_actions: list[str]) -> tuple[str, str, list[str]]:
    supporting = list(dict.fromkeys(
        span for quote in task.evidence
        if (span := source_span(quote, original, quote=True)) is not None
    ))
    primary = source_span(task.action_evidence, original, quote=True)
    if primary is None:
        # A secondary quote can replace a malformed primary only when it
        # contains the proposed action verbatim.
        primary = next(
            (fragment for fragment in supporting if source_span(task.description, fragment, quote=True)),
            None,
        )
    if primary is None or not task.description.strip():
        logger.warning("result_invalid reason=unconfirmed_action")
        raise invalid_result()

    action = source_span(task.description, primary, quote=True)
    if action is not None:
        if re.search(r"\bне\s+" + re.escape(action) + r"(?!\w)", primary, flags=re.IGNORECASE):
            logger.warning("result_invalid reason=negated_action")
            raise invalid_result()
        # Avoid borrowing an event date from another sentence accidentally
        # included in a broad evidence quote.
        primary = action_scope(primary, action, other_actions)
    else:
        # The model may turn a verb into an infinitive. Keep the actual source
        # wording instead of publishing an unverified generated description.
        description_words = set(re.findall(r"\w{3,}", normalized(task.description).casefold()))
        source_words = set(re.findall(r"\w{3,}", primary.casefold()))
        if not description_words.intersection(source_words):
            logger.warning("result_invalid reason=unrelated_action_description")
            raise invalid_result()
        if len(re.split(r"(?<=[.!?;])\s+", primary)) > 1:
            logger.warning("result_invalid reason=ambiguous_action_evidence")
            raise invalid_result()
        action = primary

    related = [primary]
    for fragment in supporting:
        if source_span(action, fragment, quote=True):
            clause = action_scope(fragment, action, other_actions)
            if clause != primary:
                related.append(clause)
    return action[:1].upper() + action[1:], primary, related


def validate_result(result: ModelResult, transcript: str) -> MeetingResult:
    if result.status == "insufficient_input":
        if result.summary.strip() or result.tasks:
            logger.warning("result_invalid reason=inconsistent_insufficient_input")
            raise invalid_result()
        raise AnalysisError(422, "insufficient_input", "Не удалось понять содержание встречи. Добавьте несколько реплик.")
    if not result.summary.strip():
        logger.warning("result_invalid reason=empty_summary")
        raise invalid_result()
    original = normalized(transcript)
    tasks = []
    for task in result.tasks:
        other_actions = [other.description for other in result.tasks if other is not task and other.description != task.description]
        description, primary, evidence = verified_action(task, original, other_actions)
        names = list(dict.fromkeys(
            span for name in task.assignees if (span := source_span(name, primary)) is not None
        ))
        # Prefer the source wording. Do not copy a date that appears elsewhere
        # in the transcript or solely in an unverified additional quote.
        deadline_evidence = [primary]
        if names:
            deadline_evidence.extend(
                fragment for fragment in evidence
                if fragment != primary and all(confirmed(name, [fragment]) for name in names)
            )
        deadline = None
        if task.deadline:
            for fragment in deadline_evidence:
                deadline = source_span(task.deadline, fragment)
                if deadline is not None:
                    break
        missing = len(task.assignees) - len(names)
        if missing or (task.deadline and deadline is None):
            logger.info("result_attributes_removed assignees=%d deadline=%s", missing, bool(task.deadline and deadline is None))
        tasks.append(Task(description=description, assignees=names, deadline=deadline))
    return MeetingResult(summary=result.summary.strip(), tasks=tasks)


class MeetingAnalysisService:
    def __init__(self, call_model: Callable[[str], Awaitable[ModelResult]]):
        self.call_model = call_model

    async def analyze(self, transcript: str) -> MeetingResult:
        return validate_result(await self.call_model(transcript), transcript)
