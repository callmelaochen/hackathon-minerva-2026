from datetime import datetime

from src.models import ProcessedDocument
from src.parsers.base import BaseParser
from src.parsers.confluence import _content_to_text


class FallbackParser(BaseParser):
    """
    Catch-all parser for unknown JSON formats. Performs best-effort extraction
    by probing common field names. Always succeeds — never raises.
    """

    def can_parse(self, raw: dict) -> bool:
        return True

    def parse(self, raw: dict, blob_name: str) -> ProcessedDocument:
        doc_id = str(
            raw.get("id") or raw.get("key") or blob_name.removesuffix(".json")
        )
        title = str(
            raw.get("title") or raw.get("name") or raw.get("summary") or blob_name
        )
        raw_content = raw.get("content") or raw.get("description") or raw.get("body") or raw
        if isinstance(raw_content, (dict, list)):
            content_text = _content_to_text(raw_content)
        else:
            content_text = str(raw_content)

        author = str(
            raw.get("author") or raw.get("reporter") or raw.get("assignee") or "unknown"
        )
        space = raw.get("space") or raw.get("project") or "unknown"

        now = datetime.now().astimezone()

        def _parse_date(val) -> datetime:
            try:
                return datetime.fromisoformat(str(val)) if val else now
            except (ValueError, TypeError):
                return now

        created_raw = raw.get("created") or raw.get("created_date") or raw.get("created_at")
        updated_raw = (
            raw.get("updated") or raw.get("last_updated")
            or raw.get("lastModified") or created_raw
        )

        labels = raw.get("labels", [])
        if not isinstance(labels, list):
            labels = []

        return ProcessedDocument(
            doc_id=doc_id,
            source_type="unknown",
            space_or_project=str(space) if isinstance(space, str) else "unknown",
            title=title,
            content_text=content_text,
            labels=labels,
            doc_type=str(raw.get("type", "unknown")).lower(),
            author=author,
            version=None,
            created_at=_parse_date(created_raw),
            last_modified=_parse_date(updated_raw),
            blob_name=blob_name,
            processed_at=now,
        )
