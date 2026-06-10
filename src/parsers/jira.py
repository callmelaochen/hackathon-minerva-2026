from datetime import datetime

from src.models import ProcessedDocument
from src.parsers.base import BaseParser


class JiraParser(BaseParser):
    def can_parse(self, raw: dict) -> bool:
        # Standard Jira export: fields wrapped in a "fields" object
        if "fields" in raw and "key" in raw:
            return True
        # Flat Jira format: all fields directly at top level
        if "key" in raw and "title" in raw and "description" in raw:
            return True
        return False

    def parse(self, raw: dict, blob_name: str) -> ProcessedDocument:
        if "fields" in raw:
            return self._parse_standard(raw, blob_name)
        return self._parse_flat(raw, blob_name)

    def _parse_standard(self, raw: dict, blob_name: str) -> ProcessedDocument:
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

    def _parse_flat(self, raw: dict, blob_name: str) -> ProcessedDocument:
        key = raw["key"]
        space = key.rsplit("-", 1)[0]  # "ABM-1001" → "ABM"
        author = raw.get("reporter") or raw.get("assignee") or "unknown"
        return ProcessedDocument(
            doc_id=key,
            source_type="jira",
            space_or_project=space,
            title=raw["title"],
            content_text=raw.get("description", ""),
            labels=raw.get("labels", []),
            doc_type=raw.get("type", "unknown").lower(),
            author=author,
            version=None,
            created_at=datetime.fromisoformat(raw["created"]),
            last_modified=datetime.fromisoformat(raw["updated"]),
            blob_name=blob_name,
            processed_at=datetime.now().astimezone(),
        )
