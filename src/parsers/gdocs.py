from src.models import ProcessedDocument
from src.parsers.base import BaseParser


class GDocsParser(BaseParser):
    def can_parse(self, raw: dict) -> bool:
        return raw.get("source") == "gdocs" or "documentId" in raw

    def parse(self, raw: dict, blob_name: str) -> ProcessedDocument:
        raise NotImplementedError("GDocs parser not yet implemented — no sample blob available")
