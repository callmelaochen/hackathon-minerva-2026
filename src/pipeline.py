import src.blob_client as blob_client
from src.models import ProcessedDocument
from src.parsers import detect_and_parse
from src.writers import FileWriter, OutputWriter


def run_pipeline(
    blob_names: list[str] | None = None,
    enrich: bool = True,
    writer: OutputWriter | None = None,
) -> list[ProcessedDocument]:
    if writer is None:
        writer = FileWriter()

    names = blob_names or blob_client.list_blobs()

    docs: list[ProcessedDocument] = []
    for name in names:
        raw = blob_client.download_blob(name)
        doc = detect_and_parse(raw, name)
        docs.append(doc)

    if enrich and docs:
        from src.enricher import enrich_documents
        docs = enrich_documents(docs)

    writer.write(docs)
    return docs
