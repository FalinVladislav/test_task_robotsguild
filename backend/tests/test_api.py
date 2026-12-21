from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app.services.meeting_analysis import MeetingAnalysisService
from app.core.errors import AnalysisError
from app.main import create_app
from app.schemas.ai_response import ModelResult
from app.core.settings import Settings


@pytest.fixture
def api():
    model = AsyncMock(return_value=ModelResult(status="ok", summary="Обсудили встречу.", tasks=[]))
    settings = Settings(ai_api_key="test-key", ai_model="test", rate_per_minute=30)
    with TestClient(create_app(settings, MeetingAnalysisService(model))) as client:
        yield client, model


@pytest.mark.parametrize("value", ["", "  \t\r\n", "\u00a0", "\ufeff\u200b", "   ", "\u202f\u2007", "\u200c\u200d\u2060"])
def test_empty(api, value):
    client, model = api
    response = client.post("/api/meetings/analyze", json={"transcript": value})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "empty_transcript"
    assert "только пробелы" in response.json()["error"]["message"]
    model.assert_not_called()


@pytest.mark.parametrize("value", [[], {"transcript": 42}, {"transcript": "x", "extra": 1}])
def test_invalid(api, value):
    client, model = api
    assert client.post("/api/meetings/analyze", json=value).status_code == 422
    model.assert_not_called()


def test_limit(api):
    client, model = api
    assert client.post("/api/meetings/analyze", json={"transcript": "😀" * 20000}).status_code == 200
    assert client.post("/api/meetings/analyze", json={"transcript": "😀" * 20001}).status_code == 413
    assert model.call_count == 1


def test_retry(api):
    client, model = api
    model.side_effect = [AnalysisError(504, "analysis_timeout", "Попробуйте ещё раз."), ModelResult(status="ok", summary="Решений нет.", tasks=[])]
    payload = {"transcript": "Обсудили план."}
    assert client.post("/api/meetings/analyze", json=payload).status_code == 504
    response = client.post("/api/meetings/analyze", json=payload)
    assert response.status_code == 200
    assert response.json() == {"summary": "Решений нет.", "tasks": []}
    assert response.headers["cache-control"] == "no-store"


def test_malformed_and_media_type(api):
    client, model = api
    assert client.post("/api/meetings/analyze", content="{", headers={"content-type":"application/json"}).status_code == 400
    assert client.post("/api/meetings/analyze", content="abc").status_code == 415
    model.assert_not_called()


def test_router_contract(api):
    client, model = api
    assert client.get("/health").json() == {"status": "ok"}
    paths = client.get("/openapi.json").json()["paths"]
    assert "post" in paths["/api/meetings/analyze"]
    assert client.post("/api/meetings/unknown").json()["error"]["code"] == "not_found"
    model.assert_not_called()


def test_analyze_through_router(api):
    client, model = api
    transcript = "Релиз в пятницу. Аня подготовит макет, Борис проверит форму."
    model.return_value = ModelResult.model_validate({
        "status": "ok",
        "summary": "Релиз в пятницу.",
        "tasks": [
            {"description": "подготовит макет", "assignees": ["Аня"], "deadline": "пятница", "action_evidence": "Аня подготовит макет.", "evidence": ["Релиз в пятницу"]},
            {"description": "проверит форму", "assignees": ["Борис"], "deadline": None, "action_evidence": "Борис проверит форму", "evidence": []},
        ],
    })
    response = client.post("/api/meetings/analyze", json={"transcript": transcript})
    assert response.status_code == 200
    assert response.json() == {"summary": "Релиз в пятницу.", "tasks": [
        {"description": "Подготовит макет", "assignees": ["Аня"], "deadline": None},
        {"description": "Проверит форму", "assignees": ["Борис"], "deadline": None},
    ]}
    model.assert_awaited_once_with(transcript)
