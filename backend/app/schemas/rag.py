
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DocumentUploadResult(BaseModel):
    """Result returned after processing an uploaded document."""

    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1)
    filename: str = Field(min_length=1)
    content_type: Literal[
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain",
    ]
    status: Literal["ready", "failed"]
    page_count: int | None = Field(default=None, ge=1)
    chunk_count: int = Field(ge=0)


class SourceReference(BaseModel):
    """A knowledge-base source supporting an assistant answer."""

    model_config = ConfigDict(extra="forbid")

    document_id: str = Field(min_length=1)
    filename: str = Field(min_length=1)
    chunk_id: str = Field(min_length=1)
    page_number: int | None = Field(default=None, ge=1)
    excerpt: str = Field(min_length=1, max_length=1000)
