import json
import os
from abc import ABC, abstractmethod
from pathlib import Path

from src.models import ProcessedDocument


class OutputWriter(ABC):
    @abstractmethod
    def write(self, docs: list[ProcessedDocument]) -> None: ...


class FileWriter(OutputWriter):
    def __init__(self, path: str | None = None):
        self.path = Path(path or os.getenv("OUTPUT_FILE_PATH", "output/processed_documents.json"))

    def write(self, docs: list[ProcessedDocument]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        existing: dict[str, dict] = {}
        if self.path.exists():
            for d in json.loads(self.path.read_text(encoding="utf-8")):
                existing[d["doc_id"]] = d
        for doc in docs:
            existing[doc.doc_id] = doc.model_dump(mode="json")
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(list(existing.values()), f, indent=2, default=str)


class BlobWriter(OutputWriter):
    # TODO: implement when team needs async Azure Blob output
    def write(self, docs: list[ProcessedDocument]) -> None:
        raise NotImplementedError("BlobWriter not yet implemented")
