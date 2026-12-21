import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.errors import AnalysisError
from app.integrations.openai_client import OpenAIAdapter
from app.schemas.ai_response import ModelResult
from app.core.settings import Settings


def test_responses_adapter_contract():
    async def run():
        adapter = OpenAIAdapter(Settings(ai_api_key="test-key", ai_model="test"))
        parsed = ModelResult.model_validate({
            "status": "ok",
            "summary": "Обсудили планы.",
            "tasks": [{
                "description": "подготовит макет", "assignees": ["Аня"],
                "deadline": None, "action_evidence": "Аня подготовит макет", "evidence": [],
            }],
        })
        adapter.client.responses.create = AsyncMock(return_value=SimpleNamespace(
            status="completed", model="test", output=[SimpleNamespace(type="message", phase="final_answer", content=[SimpleNamespace(type="output_text", text=parsed.model_dump_json())])], usage=None
        ))
        try:
            response = await adapter.analyze("Текст встречи")
            assert response == parsed
            kwargs = adapter.client.responses.create.call_args.kwargs
            assert kwargs["input"] == "Текст встречи"
            assert "Текст встречи" not in kwargs["instructions"]
            assert kwargs["text"]["format"]["schema"] == ModelResult.model_json_schema()
            assert kwargs["store"] is False
        finally:
            await adapter.close()
    asyncio.run(run())


@pytest.mark.parametrize("response,code", [
    (SimpleNamespace(status="incomplete", model="test", output=[], usage=None), "invalid_result"),
    (SimpleNamespace(status="completed", model="test", output=[], usage=None), "invalid_result"),
    (SimpleNamespace(status="completed", model="test", output=[SimpleNamespace(type="message", content=[SimpleNamespace(type="refusal")])], usage=None), "analysis_refused"),
])
def test_incomplete_or_refused_response(response, code):
    async def run():
        adapter = OpenAIAdapter(Settings(ai_api_key="test-key", ai_model="test"))
        adapter.client.responses.create = AsyncMock(return_value=response)
        try:
            with pytest.raises(AnalysisError) as error:
                await adapter.analyze("Текст")
            assert error.value.code == code
        finally:
            await adapter.close()
    asyncio.run(run())
