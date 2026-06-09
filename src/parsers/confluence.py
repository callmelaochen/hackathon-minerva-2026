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


class ConfluenceParser(BaseParser):
    def can_parse(self, raw: dict) -> bool:
        return raw.get("type") == "page" and "space" in raw

    def parse(self, raw: dict, blob_name: str) -> ProcessedDocument:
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
