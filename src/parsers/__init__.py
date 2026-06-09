from src.models import ProcessedDocument
from src.parsers.confluence import ConfluenceParser
from src.parsers.gdocs import GDocsParser
from src.parsers.jira import JiraParser

_parsers = [ConfluenceParser(), JiraParser(), GDocsParser()]


def detect_and_parse(raw: dict, blob_name: str) -> ProcessedDocument:
    for parser in _parsers:
        if parser.can_parse(raw):
            return parser.parse(raw, blob_name)
    raise ValueError(f"No parser matched blob: {blob_name} (top-level keys: {list(raw.keys())})")
