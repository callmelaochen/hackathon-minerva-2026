import json
import os
import sys

import anthropic

from src.models import ProcessedDocument

_client = anthropic.Anthropic()  # picks up ANTHROPIC_API_KEY and ANTHROPIC_BASE_URL from env
_MODEL = os.getenv("ENRICHMENT_MODEL", "claude-haiku-4-5-20251001")
_CONTENT_LIMIT = 3000


def enrich_documents(docs: list[ProcessedDocument]) -> list[ProcessedDocument]:
    return [_enrich_one(doc) for doc in docs]


def _enrich_one(doc: ProcessedDocument) -> ProcessedDocument:
    content_preview = doc.content_text[:_CONTENT_LIMIT]

    prompt = f"""Analyze this internal company document and return ONLY a valid JSON object with no other text.

Title: {doc.title}
Source: {doc.source_type} ({doc.doc_type})
Content: {content_preview}

Return exactly this JSON structure:
{{"summary": "2-3 sentence summary of what this document is about and why it matters", "keywords": ["keyword1", "keyword2", "keyword3", "keyword4", "keyword5", "keyword6", "keyword7", "keyword8", "keyword9", "keyword10"]}}"""

    try:
        message = _client.messages.create(
            model=_MODEL,
            max_tokens=512,
            system="You respond only with raw JSON. No markdown, no code blocks, no explanation.",
            messages=[{"role": "user", "content": prompt}],
        )
        text = message.content[0].text.strip()
        if text.startswith("```"):
            text = text.split("```", 2)[1]
            if text.startswith("json"):
                text = text[4:]
        result = json.loads(text.strip())
        return doc.model_copy(update={
            "summary": result.get("summary", ""),
            "keywords": result.get("keywords", []),
        })
    except Exception as e:
        print(f"Warning: enrichment failed for {doc.blob_name}: {e}", file=sys.stderr)
        return doc
