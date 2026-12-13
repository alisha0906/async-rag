from typing import Literal, Optional

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000, description="Question about the document")


class ChatResponse(BaseModel):
    job_id: str
    status: Literal["queued"] = "queued"


class Source(BaseModel):
    source: Optional[str] = None
    page: Optional[str] = None
    snippet: str


class Result(BaseModel):
    answer: str
    sources: list[Source]


class JobResponse(BaseModel):
    job_id: str
    status: str  # queued | started | finished | failed | ...
    logs: list[str] = Field(default_factory=list, description="Progress messages from the worker")
    result: Optional[Result] = None
    error: Optional[str] = None
