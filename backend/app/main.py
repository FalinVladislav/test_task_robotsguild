import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles

from app.api import meetings, system
from app.api.errors import error_response
from app.core.errors import AnalysisError
from app.core.limits import RequestLimits
from app.core.settings import Settings
from app.integrations.openai_client import OpenAIAdapter
from app.services.meeting_analysis import MeetingAnalysisService

logger = logging.getLogger("uvicorn.error")


def create_app(settings: Settings | None = None, service: MeetingAnalysisService | None = None):
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        config = settings or Settings()
        adapter = None
        if service is None:
            if not config.ai_api_key.get_secret_value().strip():
                raise RuntimeError("AI_API_KEY must be configured")
            adapter = OpenAIAdapter(config)
        app.state.service = service or MeetingAnalysisService(adapter.analyze)
        app.state.limits = RequestLimits(config)
        app.state.model_name = config.ai_model
        logger.info("AI configured model=%s mode=%s", config.ai_model, config.ai_mode)
        try:
            yield
        finally:
            if adapter:
                await adapter.close()

    app = FastAPI(title="Итоги встречи", lifespan=lifespan)

    @app.exception_handler(AnalysisError)
    async def handle_analysis_error(_request, exc):
        return error_response(exc)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request, _exc):
        return error_response(AnalysisError(422, "invalid_input", "Проверьте текст встречи."))

    app.include_router(meetings.router)
    app.include_router(system.router)

    if (system.DIST / "assets").exists():
        app.mount("/assets", StaticFiles(directory=system.DIST / "assets"), name="assets")

    return app


app = create_app()
