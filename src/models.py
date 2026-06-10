from datetime import datetime

from pydantic import BaseModel


class ProcessedDocument(BaseModel):
    doc_id: str
    source_type: str  # "confluence", "jira", "gdocs", "unknown", or future types
    space_or_project: str
    title: str
    content_text: str
    summary: str = ""
    keywords: list[str] = []
    labels: list[str] = []
    doc_type: str
    author: str
    version: int | None = None
    created_at: datetime
    last_modified: datetime
    blob_name: str
    processed_at: datetime
