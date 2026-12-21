from typing import Literal

from .base import StrictModel
from .meeting import Task


class ModelTask(Task):
    action_evidence: str
    evidence: list[str]


class ModelResult(StrictModel):
    status: Literal["ok", "insufficient_input"]
    summary: str
    tasks: list[ModelTask]
