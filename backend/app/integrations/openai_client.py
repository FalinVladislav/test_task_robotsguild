import asyncio
import json
import logging

import openai
from openai import AsyncOpenAI
from pydantic import ValidationError

from app.core.errors import AnalysisError, invalid_result, unavailable
from app.prompts.meeting_analysis import SYSTEM_PROMPT
from app.schemas.ai_response import ModelResult
from app.core.settings import Settings

logger = logging.getLogger("uvicorn.error")


class OpenAIAdapter:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = AsyncOpenAI(
            base_url=str(settings.ai_base_url),
            api_key=settings.ai_api_key.get_secret_value(),
            timeout=settings.ai_timeout,
            max_retries=0,
        )

    async def close(self):
        await self.client.close()

    async def analyze(self, transcript: str) -> ModelResult:
        try:
            async with asyncio.timeout(self.settings.ai_timeout):
                if self.settings.ai_mode == "responses":
                    response = await self.client.responses.create(
                        model=self.settings.ai_model, instructions=SYSTEM_PROMPT,
                        input=transcript,
                        text={"format": {"type": "json_schema", "name": "ModelResult", "strict": True,
                                         "schema": ModelResult.model_json_schema()}},
                        store=False, max_output_tokens=self.settings.ai_max_output_tokens,
                    )
                    logger.info("provider_response requested_model=%s actual_model=%s status=%s tokens=%s",
                                self.settings.ai_model, response.model, response.status,
                                getattr(response.usage, "total_tokens", None))
                    parts = [part for item in response.output if getattr(item, "type", None) == "message"
                             and getattr(item, "phase", None) in (None, "final_answer")
                             for part in getattr(item, "content", [])]
                    if any(getattr(part, "type", None) == "refusal" for part in parts):
                        raise AnalysisError(422, "analysis_refused", "Модель не смогла обработать этот фрагмент. Измените текст и попробуйте снова.")
                    if response.status != "completed":
                        logger.warning("provider_incomplete status=%s", response.status)
                        raise invalid_result()
                    output_text = "".join(part.text for part in parts if getattr(part, "type", None) == "output_text")
                    if not output_text.strip():
                        logger.warning("provider_empty_output types=%s", [item.type for item in response.output])
                        raise invalid_result()
                    result = ModelResult.model_validate_json(output_text)
                else:
                    schema = ModelResult.model_json_schema()
                    instruction = SYSTEM_PROMPT
                    if self.settings.ai_mode == "chat_schema":
                        fmt = {"type": "json_schema", "json_schema": {"name": "meeting_result", "strict": True, "schema": schema}}
                    else:
                        fmt = {"type": "json_object"}
                        instruction += "\nJSON schema: " + json.dumps(schema, ensure_ascii=False)
                    response = await self.client.chat.completions.create(
                        model=self.settings.ai_model,
                        messages=[{"role": "system", "content": instruction}, {"role": "user", "content": transcript}],
                        response_format=fmt, max_completion_tokens=self.settings.ai_max_output_tokens,
                    )
                    if not response.choices:
                        raise invalid_result()
                    choice = response.choices[0]
                    if choice.message.refusal or choice.finish_reason == "content_filter":
                        raise AnalysisError(422, "analysis_refused", "Модель не смогла обработать этот фрагмент. Измените текст и попробуйте снова.")
                    if choice.finish_reason != "stop" or not choice.message.content:
                        raise invalid_result()
                    result = ModelResult.model_validate_json(choice.message.content)
                usage = getattr(response, "usage", None)
                if usage:
                    logger.info("model_usage model=%s tokens=%s", self.settings.ai_model, getattr(usage, "total_tokens", None))
                return result
        except (TimeoutError, openai.APITimeoutError) as exc:
            raise AnalysisError(504, "analysis_timeout", "Обработка заняла слишком много времени. Попробуйте ещё раз.") from exc
        except (openai.LengthFinishReasonError, ValidationError, ValueError, TypeError) as exc:
            logger.warning("provider_parse_error type=%s", type(exc).__name__)
            raise invalid_result() from exc
        except openai.ContentFilterFinishReasonError as exc:
            raise AnalysisError(422, "analysis_refused", "Модель не смогла обработать этот фрагмент. Измените текст и попробуйте снова.") from exc
        except openai.APIError as exc:
            logger.warning("provider_error type=%s status=%s", type(exc).__name__, getattr(exc, "status_code", None))
            raise unavailable() from exc
