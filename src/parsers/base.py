from abc import ABC, abstractmethod

from src.models import ProcessedDocument


class BaseParser(ABC):
    @abstractmethod
    def can_parse(self, raw: dict) -> bool: ...

    @abstractmethod
    def parse(self, raw: dict, blob_name: str) -> ProcessedDocument: ...
