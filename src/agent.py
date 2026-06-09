import json
import os
from pathlib import Path

import anthropic

import src.blob_client as blob_client
from src.parsers import detect_and_parse
from src.pipeline import run_pipeline

_client = anthropic.Anthropic()
_AGENT_MODEL = os.getenv("AGENT_MODEL", "claude-sonnet-4-6")
_OUTPUT_PATH = Path(os.getenv("OUTPUT_FILE_PATH", "output/processed_documents.json"))

_SYSTEM = (
    "You are a helpful data pipeline assistant for the Minerva documentation service. "
    "Always respond in clean plain text. "
    "Use a dash (-) for list items. "
    "Separate sections with a blank line. "
    "Do not use markdown syntax such as **, ##, |---|, or backticks."
)

TOOLS = [
    {
        "name": "list_available_blobs",
        "description": "List all blob filenames available in Azure storage.",
        "input_schema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "find_blobs_by_keyword",
        "description": (
            "Scan all blobs in Azure storage and return the names of those whose content "
            "contains the given keyword. Use this when the user wants to find documents "
            "matching a topic before deciding whether to process them. "
            "More reliable than search_by_keyword for unprocessed files."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "keyword": {
                    "type": "string",
                    "description": "Keyword to search for inside blob content",
                }
            },
            "required": ["keyword"],
        },
    },
    {
        "name": "process_blob",
        "description": (
            "Process a blob through the full pipeline: parse + LLM enrichment + write to output file. "
            "Use when the user asks to 'process', 'enrich', or 'run' a specific document."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "blob_name": {
                    "type": "string",
                    "description": "Blob filename, e.g. 'TICKET-1234.json'",
                }
            },
            "required": ["blob_name"],
        },
    },
    {
        "name": "get_processed_document",
        "description": (
            "Fetch and parse a blob to read its content without saving. "
            "Use when you need to answer questions about a document. "
            "If you are unsure of the exact blob name, call list_available_blobs first."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "blob_name": {
                    "type": "string",
                    "description": "Blob filename, e.g. 'TICKET-1234.json'",
                }
            },
            "required": ["blob_name"],
        },
    },
    {
        "name": "search_by_keyword",
        "description": (
            "Search already-processed documents in the output file by keyword. "
            "Matches against title, labels, doc_type, and summary. "
            "Only covers documents that have already been processed and saved."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "keyword": {"type": "string", "description": "Keyword to search for"}
            },
            "required": ["keyword"],
        },
    },
]


def _execute_tool(name: str, inputs: dict) -> str:
    if name == "list_available_blobs":
        return json.dumps(blob_client.list_blobs())

    if name == "find_blobs_by_keyword":
        keyword = inputs["keyword"].lower()
        matches = []
        for blob_name in blob_client.list_blobs():
            try:
                raw = blob_client.download_blob(blob_name)
                if keyword in json.dumps(raw).lower():
                    matches.append(blob_name)
            except Exception:
                pass
        return json.dumps({"matching_blobs": matches, "count": len(matches)})

    if name == "process_blob":
        docs = run_pipeline(blob_names=[inputs["blob_name"]], enrich=True)
        return json.dumps(docs[0].model_dump(mode="json"), default=str)

    if name == "get_processed_document":
        raw = blob_client.download_blob(inputs["blob_name"])
        doc = detect_and_parse(raw, inputs["blob_name"])
        return json.dumps(doc.model_dump(mode="json"), default=str)

    if name == "search_by_keyword":
        if not _OUTPUT_PATH.exists():
            return json.dumps({"matches": [], "note": "No processed documents yet — run /process first."})
        keyword = inputs["keyword"].lower()
        docs = json.loads(_OUTPUT_PATH.read_text(encoding="utf-8"))
        matches = [
            {"doc_id": d["doc_id"], "title": d["title"], "doc_type": d["doc_type"], "summary": d.get("summary", "")}
            for d in docs
            if keyword in d["title"].lower()
            or keyword in " ".join(d.get("labels", [])).lower()
            or keyword in d.get("doc_type", "").lower()
            or keyword in d.get("summary", "").lower()
        ]
        return json.dumps({"matches": matches})

    return json.dumps({"error": f"Unknown tool: {name}"})


def run_agent(question: str) -> dict:
    messages = [{"role": "user", "content": question}]
    tool_calls_made = []

    while True:
        response = _client.messages.create(
            model=_AGENT_MODEL,
            max_tokens=2048,
            system=_SYSTEM,
            tools=TOOLS,
            messages=messages,
        )

        if response.stop_reason == "end_turn":
            reply = next((b.text for b in response.content if hasattr(b, "text")), "")
            return {"reply": reply, "tool_calls_made": tool_calls_made}

        if response.stop_reason == "tool_use":
            messages.append({"role": "assistant", "content": response.content})
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    tool_calls_made.append({"tool": block.name, "input": block.input})
                    try:
                        result = _execute_tool(block.name, block.input)
                    except Exception as e:
                        result = json.dumps({"error": str(e)})
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result,
                    })
            messages.append({"role": "user", "content": tool_results})
            continue

        break

    return {"reply": "Agent ended unexpectedly.", "tool_calls_made": tool_calls_made}
