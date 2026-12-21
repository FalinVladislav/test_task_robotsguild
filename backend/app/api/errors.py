from fastapi.responses import JSONResponse

from app.core.errors import AnalysisError


def error_response(error: AnalysisError):
    headers = {"Cache-Control": "no-store"}
    if error.retry_after is not None:
        headers["Retry-After"] = str(error.retry_after)
    return JSONResponse(status_code=error.status, content={"error": {"code": error.code, "message": error.message}}, headers=headers)
