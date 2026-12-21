import unicodedata

from pydantic import StrictStr

from .base import StrictModel

MAX_CHARS = 20_000
EMPTY_TRANSCRIPT_MESSAGE = "Вставьте текст встречи. Поле не может быть пустым или содержать только пробелы."


def is_blank_transcript(value: str) -> bool:
    return all(char.isspace() or unicodedata.category(char) == "Cf" for char in value)


def normalize_lines(value: str) -> str:
    return value.replace("\r\n", "\n").replace("\r", "\n")


class MeetingRequest(StrictModel):
    transcript: StrictStr


class Task(StrictModel):
    description: str
    assignees: list[str]
    deadline: str | None


class MeetingResult(StrictModel):
    summary: str
    tasks: list[Task]
