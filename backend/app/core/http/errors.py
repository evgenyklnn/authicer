from fastapi.responses import JSONResponse

from app.schemas.errors import ErrorBody, ErrorResponse


def error_json(status_code: int, code: str, message: str, request_id: str) -> JSONResponse:
    """Build unified API error response payload."""
    body = ErrorResponse(error=ErrorBody(code=code, message=message, request_id=request_id))
    return JSONResponse(status_code=status_code, content=body.model_dump(by_alias=True))
