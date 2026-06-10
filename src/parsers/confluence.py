from datetime import datetime
from html.parser import HTMLParser

from src.models import ProcessedDocument
from src.parsers.base import BaseParser


class _HTMLStripper(HTMLParser):
    def __init__(self):
        super().__init__()
        self._parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self._parts.append(data)

    def get_text(self) -> str:
        return " ".join(p.strip() for p in self._parts if p.strip())


def _strip_html(html: str) -> str:
    stripper = _HTMLStripper()
    stripper.feed(html)
    return stripper.get_text()


def _content_to_text(obj, _depth: int = 0) -> str:
    """Recursively flatten a nested dict/list into readable plain text."""
    if isinstance(obj, str):
        return obj
    if isinstance(obj, (int, float, bool)):
        return str(obj)
    if obj is None:
        return ""
    if isinstance(obj, list):
        parts = [_content_to_text(i, _depth) for i in obj]
        return " ".join(p for p in parts if p)
    if isinstance(obj, dict):
        parts = []
        for k, v in obj.items():
            text = _content_to_text(v, _depth + 1)
            if text:
                parts.append(f"{k.replace('_', ' ')}: {text}")
        return ". ".join(parts)
    return ""


class ConfluenceParser(BaseParser):
    def can_parse(self, raw: dict) -> bool:
        # Standard Confluence API export
        if raw.get("type") == "page" and "space" in raw:
            return True
        # Simplified Confluence format used in some internal exports
        if raw.get("type") == "confluence_page":
            return True
        return False

    def parse(self, raw: dict, blob_name: str) -> ProcessedDocument:
        if raw.get("type") == "page":
            return self._parse_standard(raw, blob_name)
        return self._parse_simple(raw, blob_name)

    def _parse_standard(self, raw: dict, blob_name: str) -> ProcessedDocument:
        labels = raw.get("metadata", {}).get("labels", [])
        doc_type = next(
            (l["name"] for l in labels if l.get("prefix") == "doc-type"),
            "unknown",
        )
        return ProcessedDocument(
            doc_id=str(raw["id"]),
            source_type="confluence",
            space_or_project=raw["space"]["key"],
            title=raw["title"],
            content_text=_strip_html(raw["body"]["storage"]["value"]),
            labels=[l["name"] for l in labels],
            doc_type=doc_type,
            author=raw["version"]["by"]["displayName"],
            version=raw["version"]["number"],
            created_at=datetime.fromisoformat(raw["created"]),
            last_modified=datetime.fromisoformat(raw["lastModified"]),
            blob_name=blob_name,
            processed_at=datetime.now().astimezone(),
        )

    def _parse_simple(self, raw: dict, blob_name: str) -> ProcessedDocument:
        content = raw.get("content", {})
        content_text = _content_to_text(content) if isinstance(content, (dict, list)) else str(content)
        return ProcessedDocument(
            doc_id=str(raw["id"]),
            source_type="confluence",
            space_or_project=raw.get("space", "unknown"),
            title=raw["title"],
            content_text=content_text,
            labels=[],
            doc_type="page",
            author=raw.get("author", "unknown"),
            version=None,
            created_at=datetime.fromisoformat(raw["created_date"]),
            last_modified=datetime.fromisoformat(raw["last_updated"]),
            blob_name=blob_name,
            processed_at=datetime.now().astimezone(),
        )
