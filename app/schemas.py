from typing import Optional

from pydantic import BaseModel, Field


class GenerationRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=2000)
    # Flux runs best at 1024x1024; keep dimensions on the 64px grid the model expects.
    width: int = Field(default=1024, ge=256, le=1024, multiple_of=64)
    height: int = Field(default=1024, ge=256, le=1024, multiple_of=64)
    # FLUX.1-schnell is a few-step model (4 steps is the sweet spot).
    steps: int = Field(default=4, ge=1, le=8)
    seed: Optional[int] = Field(default=None, ge=0)


class JobEnqueuedResponse(BaseModel):
    job_id: str
    status: str
    status_url: str


class JobStatusResponse(BaseModel):
    job_id: str
    status: str
    model: str
    image_url: Optional[str] = None
    latency_ms: Optional[int] = None
    error: Optional[str] = None


class HealthResponse(BaseModel):
    status: str


class ReadyResponse(BaseModel):
    status: str
    worker_alive: bool
    model: str
