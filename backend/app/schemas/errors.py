from pydantic import BaseModel, Field


class ErrorBody(BaseModel):
    code: str = Field(..., description="Стабильный код для клиента")
    message: str
    request_id: str = Field(..., serialization_alias="requestId")

    model_config = {"populate_by_name": True}


class ErrorResponse(BaseModel):
    error: ErrorBody
