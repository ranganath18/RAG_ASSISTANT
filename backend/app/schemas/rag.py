
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DocumentUploadResult(BaseModel):
    """Result returned after processing or registering an uploaded document."""

    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1)
    filename: str = Field(min_length=1)
    content_type: Literal[
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain",
    ]
    status: Literal["pending", "processing", "indexed", "failed"]
    page_count: int | None = Field(default=None, ge=1)
    chunk_count: int = Field(default=0, ge=0)


class SourceReference(BaseModel):
    """A knowledge-base source supporting an assistant answer."""

    model_config = ConfigDict(extra="forbid")

    source_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    filename: str = Field(min_length=1)
    page_number: int | None = Field(default=None, ge=1)
    chunk_id: str = Field(min_length=1)
    excerpt: str = Field(min_length=1, max_length=1000)
    score: float
