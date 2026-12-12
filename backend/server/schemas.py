from pydantic import BaseModel, Field, field_validator


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)

    @field_validator("question")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 3:
            raise ValueError("Question is too short")
        return v


class Health(BaseModel):
    status: str
    configured: bool
    version: str
    provider: str | None = None
    model: str | None = None
    detail: str | None = None


class BillSummary(BaseModel):
    id: str
    filename: str
    created_at: str
    status: str
    error: str | None = None
    provider: str | None = None
    bill_month: str | None = None
    current_bill: float | None = None
    units_consumed: float | None = None
    warnings: int = 0
