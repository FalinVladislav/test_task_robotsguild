from pydantic import StrictStr

from .base import StrictModel

MAX_CHARS = 20_000
BLANK = " \t\n\r\v\f\x1c\x1d\x1e\x1f\x85\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff\u200b"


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
