from datetime import datetime

from src.models import ProcessedDocument
from src.parsers.base import BaseParser


class JiraParser(BaseParser):
    def can_parse(self, raw: dict) -> bool:
        return "fields" in raw and "key" in raw

    def parse(self, raw: dict, blob_name: str) -> ProcessedDocument:
        fields = raw["fields"]
        assignee = fields.get("assignee") or fields.get("reporter") or {}

        return ProcessedDocument(
            doc_id=raw["key"],
            source_type="jira",
            space_or_project=fields["project"]["key"],
            title=fields["summary"],
            content_text=fields.get("description") or "",
            labels=fields.get("labels", []),
            doc_type=fields["issuetype"]["name"].lower(),
            author=assignee.get("displayName", "unknown"),
            version=None,
            created_at=datetime.fromisoformat(fields["created"]),
            last_modified=datetime.fromisoformat(fields["updated"]),
            blob_name=blob_name,
            processed_at=datetime.now().astimezone(),
        )
