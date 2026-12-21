from fastapi import APIRouter
from fastapi.responses import FileResponse, JSONResponse

from app.api.errors import error_response
from app.core.errors import AnalysisError
from app.core.settings import ROOT

router = APIRouter()
DIST = ROOT / "frontend" / "dist"


@router.get("/health")
async def health():
    return {"status": "ok"}

@router.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
async def missing_api(path: str):
    return error_response(AnalysisError(404, "not_found", "Адрес API не найден."))

@router.get("/", include_in_schema=False)
async def index():
    if (DIST / "index.html").exists():
        return FileResponse(DIST / "index.html")
    return JSONResponse({"message": "Соберите frontend или запустите Vite."}, status_code=503)

