import json
import logging
from time import perf_counter
from uuid import uuid4

from fastapi import APIRouter, Request, Response
from pydantic import ValidationError

from app.api.errors import error_response
from app.core.errors import AnalysisError
from app.prompts.meeting_analysis import PROMPT_VERSION
from app.schemas.errors import ErrorResponse
from app.schemas.meeting import EMPTY_TRANSCRIPT_MESSAGE, MAX_CHARS, MeetingRequest, MeetingResult, is_blank_transcript, normalize_lines

router = APIRouter(prefix="/api/meetings")
logger = logging.getLogger("uvicorn.error")
MAX_BODY = 256 * 1024


async def read_transcript(request: Request) -> str:
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        raise AnalysisError(415, "unsupported_media_type", "Не удалось отправить текст. Проверьте формат запроса.")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_BODY:
            raise AnalysisError(413, "input_too_long", "Сократите текст до 20 000 символов.")
        body.extend(chunk)
    try:
        data = json.loads(body)
    except (ValueError, UnicodeError) as exc:
        raise AnalysisError(400, "invalid_request", "Не удалось прочитать запрос. Попробуйте ещё раз.") from exc
    try:
        transcript = normalize_lines(MeetingRequest.model_validate(data).transcript)
        transcript.encode("utf-8")
    except (ValidationError, UnicodeError) as exc:
        raise AnalysisError(422, "invalid_input", "Проверьте текст встречи.") from exc
    if is_blank_transcript(transcript):
        raise AnalysisError(422, "empty_transcript", EMPTY_TRANSCRIPT_MESSAGE)
    if len(transcript) > MAX_CHARS:
        raise AnalysisError(413, "input_too_long", "Сократите текст до 20 000 символов.")
    return transcript


@router.post("/analyze", response_model=MeetingResult,
          responses={code: {"model": ErrorResponse} for code in (400, 413, 415, 422, 429, 500, 502, 503, 504)},
          openapi_extra={"requestBody": {"required": True, "content": {"application/json": {"schema": MeetingRequest.model_json_schema()}}}})
async def analyze(request: Request, response: Response):
    started = perf_counter()
    request_id = uuid4().hex
    size = 0
    outcome = "ok"
    acquired = False
    try:
        transcript = await read_transcript(request)
        size = len(transcript)
        request.app.state.limits.acquire(request.client.host if request.client else "unknown")
        acquired = True
        result = await request.app.state.service.analyze(transcript)
        response.headers["Cache-Control"] = "no-store"
        return result
    except AnalysisError as exc:
        outcome = exc.code
        return error_response(exc)
    except Exception as exc:
        outcome = "internal_error"
        logger.error("request_failed type=%s", type(exc).__name__)
        return error_response(AnalysisError(500, outcome, "Не удалось обработать встречу. Попробуйте ещё раз."))
    finally:
        if acquired:
            request.app.state.limits.release()
        logger.info("analysis id=%s result=%s duration_ms=%d chars=%d prompt=%s model=%s", request_id, outcome, (perf_counter()-started)*1000, size, PROMPT_VERSION, request.app.state.model_name)

