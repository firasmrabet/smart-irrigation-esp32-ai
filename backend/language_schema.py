from pydantic import BaseModel, ConfigDict, Field
from typing import Literal


class Intent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intent: Literal[
        "water", "orient", "stop", "status", "temperature", "recommend", "overview", "help", "clarify"
    ]
    zone: int | None = Field(default=None, ge=1, le=2)
    duration: float = Field(default=3, ge=1, le=900, allow_inf_nan=False)
    conditional: bool = False
    message: str | None = Field(default=None, max_length=250)
