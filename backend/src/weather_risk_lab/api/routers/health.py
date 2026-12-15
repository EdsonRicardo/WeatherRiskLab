from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


@router.get("/health", description="Check whether the API process is responding.")
async def health() -> HealthResponse:
    return HealthResponse()
