# hackathon-minerva-2026

## What this repo does

This is the **raw data processing pipeline** for the Minerva 2026 hackathon project — a multi-team **Fact-Verified Documentation Service** that gathers internal company documents and returns the highest-confidence match for a user query.

This repo's specific job:
1. Read raw JSON document exports from Azure Blob Storage
2. Parse and normalize them into a unified `ProcessedDocument` schema (regardless of source system)
3. Enrich with LLM-generated summaries and keywords (Claude)
4. Expose structured output via three run modes: scheduled batch, on-demand, and LLM agent query
5. Write results to a local JSON file (temporary use) and return via REST API for direct consumption by other services

This repo does **not** handle confidence scoring or final document ranking — that is a downstream team's responsibility.

---

## Data source

**Azure Blob Storage**
- Account: `ecosamplestorage`
- Container: `sample-rawdata`
- URL: `https://ecomsamplestorage.blob.core.windows.net`
- Auth: SAS token (set `AZURE_SAS_TOKEN` in `.env`)

The container holds JSON exports from multiple source systems. Two source types confirmed so far:

### Confluence pages
Detection: top-level `"type": "page"` key present.

```json
{
  "id": "98768",
  "type": "page",
  "status": "current",
  "title": "...",
  "space": { "key": "ENGDOCS", "name": "Engineering Documentation" },
  "version": { "number": 5, "when": "2026-05-30T...", "by": { "displayName": "...", "email": "..." } },
  "body": { "storage": { "value": "<h1>...</h1>..." } },
  "metadata": {
    "labels": [
      { "prefix": "team",     "name": "communications" },
      { "prefix": "service",  "name": "notification-service" },
      { "prefix": "doc-type", "name": "sla" }
    ]
  },
  "created": "2025-12-01T...",
  "lastModified": "2026-05-30T..."
}
```

Notes:
- `body.storage.value` is HTML — strip with BeautifulSoup to get plain text
- `doc-type` label gives classification (e.g. `sla`, `architecture`, `runbook`)

### Jira tickets
Detection: top-level `"fields"` key present.

```json
{
  "id": "10001",
  "key": "TICKET-1234",
  "fields": {
    "summary": "...",
    "description": "plain text, no HTML",
    "issuetype": { "name": "Bug" },
    "priority": { "name": "High" },
    "status": { "name": "In Progress" },
    "project": { "key": "PAY", "name": "Payment Services" },
    "created": "2026-05-15T...",
    "updated": "2026-05-28T...",
    "assignee": { "displayName": "...", "emailAddress": "..." },
    "reporter": { "displayName": "...", "emailAddress": "..." },
    "labels": ["production", "payment-service", "database"],
    "components": [{ "name": "Payment Service" }],
    "customfield_service": "payment-service",
    "customfield_environment": "production",
    "customfield_severity": "SEV-2",
    "resolution": null
  }
}
```

### Google Docs
Schema not yet confirmed — stub parser to be filled in once sample blob is obtained.

---

## Output schema

Every blob, regardless of source, is normalized to `ProcessedDocument`:

```python
class ProcessedDocument(BaseModel):
    doc_id: str               # raw "id" or "key"
    source_type: str          # "confluence" | "jira" | "gdocs"
    space_or_project: str     # Confluence space key or Jira project key
    title: str
    content_text: str         # plain text (HTML stripped for Confluence)
    summary: str              # LLM-generated 2-3 sentences
    keywords: list[str]       # LLM-extracted top ~10 keywords
    labels: list[str]         # all label names
    doc_type: str             # classification (sla / architecture / bug / etc.)
    author: str               # last editor / assignee
    version: int | None
    created_at: datetime
    last_modified: datetime
    blob_name: str            # original filename in Azure container
    processed_at: datetime
```

---

## Project structure

```
hackathon-minerva-2026/
├── src/
│   ├── models.py              # ProcessedDocument (Pydantic v2)
│   ├── blob_client.py         # Azure Blob Storage read layer (input)
│   ├── parsers/
│   │   ├── base.py            # Abstract parser + detect_and_parse() registry
│   │   ├── confluence.py      # Confluence JSON → ProcessedDocument
│   │   ├── jira.py            # Jira ticket → ProcessedDocument
│   │   └── gdocs.py           # Google Docs → ProcessedDocument (stub)
│   ├── enricher.py            # LLM enrichment: summary + keywords
│   ├── writers.py             # Output writers: FileWriter (now) + BlobWriter (future Azure)
│   ├── pipeline.py            # Core: blob → parse → enrich → write + return list[ProcessedDocument]
│   ├── agent.py               # Claude agent tools + query loop
│   ├── api.py                 # FastAPI app
│   └── scheduler.py           # APScheduler cron runner
├── scripts/
│   └── run_once.py            # CLI on-demand runner
├── output/
│   └── .gitkeep               # processed_documents.json written here at runtime (gitignored)
├── tests/
│   ├── sample_data/           # Sample JSONs for unit tests
│   └── test_parsers.py
├── .env.example
├── requirements.txt
└── pyproject.toml
```

---

## Environment variables

Copy `.env.example` to `.env` and fill in:

```env
AZURE_STORAGE_ACCOUNT_URL=https://ecomsamplestorage.blob.core.windows.net
AZURE_CONTAINER_NAME=sample-rawdata
AZURE_SAS_TOKEN=<generate: Azure Portal → ecosamplestorage → Containers → sample-rawdata → Shared access tokens, Read+List>

ANTHROPIC_API_KEY=<your key>
ENRICHMENT_MODEL=claude-haiku-4-5-20251001   # fast/cheap for per-doc enrichment
AGENT_MODEL=claude-sonnet-4-6                # for interactive query mode

SCHEDULE_CRON=0 * * * *   # default: hourly
OUTPUT_FILE_PATH=output/processed_documents.json   # local file written after each run
```

---

## Three run modes

### 1. Scheduled batch
```bash
python -m src.scheduler
```
APScheduler runs `pipeline.run_pipeline()` on the `SCHEDULE_CRON` interval. Processes all blobs, logs results.

### 2. On-demand CLI
```bash
python scripts/run_once.py                                    # all blobs
python scripts/run_once.py --blob notification-service-sla.json
python scripts/run_once.py --no-enrich                       # skip LLM, faster
```
Prints JSON array of `ProcessedDocument` to stdout and writes to `OUTPUT_FILE_PATH`.

### 3. API (on-demand + LLM agent)
```bash
uvicorn src.api:app --reload
```

| Endpoint | Purpose |
|---|---|
| `GET /health` | Liveness check |
| `POST /process` | Body: `{"blob_names": [...]}` or `{}` for all. Returns `list[ProcessedDocument]` |
| `POST /query` | Body: `{"question": "..."}`. Claude agent answers or triggers processing in natural language |

**LLM agent supports two kinds of natural language requests via `POST /query`:**

| Example user message | What Claude does |
|---|---|
| `"Process TICKET-1234.json for me"` | calls `process_blob` tool → full pipeline (parse + enrich + write to file) → confirms done with result |
| `"Process all files in Azure storage"` | calls `list_available_blobs` then `process_blob` for each → writes all to output file |
| `"What is the SLA for the notification service?"` | calls `get_processed_document` (read-only, no file write) → Claude reads content and answers |
| `"What files are available in Azure?"` | calls `list_available_blobs` → Claude lists them |

**Agent tools in `src/agent.py`:**

| Tool | Triggers enrichment + file write | Purpose |
|---|---|---|
| `list_available_blobs` | No | Returns all blob names in the container |
| `process_blob(blob_name)` | **Yes** | Runs full pipeline on one blob: parse + enrich + write to `OUTPUT_FILE_PATH`. Returns `ProcessedDocument` |
| `get_processed_document(blob_name)` | No | Fetch + parse only (no enrich, no write). Used when Claude just needs to read content to answer a question |
| `search_by_keyword(keyword)` | No | Filters already-processed docs in `OUTPUT_FILE_PATH` by keyword match in title/labels |

---

## Dependencies

```
azure-storage-blob>=12.20
azure-identity>=1.16
anthropic>=0.40
fastapi>=0.111
uvicorn[standard]>=0.30
apscheduler>=3.10
python-dotenv>=1.0
pydantic>=2.7
beautifulsoup4>=4.12
```

Install: `pip install -r requirements.txt`

---

## Build order

Build in this sequence — each step depends on the previous:

1. `src/models.py` — define `ProcessedDocument`; everything else depends on this
2. `src/blob_client.py` — verify Azure SAS auth works against the real container
3. `src/parsers/confluence.py` + `src/parsers/jira.py` — validate against sample JSONs in `tests/sample_data/`
4. `src/writers.py` + `src/pipeline.py` + `scripts/run_once.py` — end-to-end flow without LLM; confirm file written to `output/`
5. `src/enricher.py` — add Claude enrichment, verify summary/keyword quality
6. `src/api.py` (`POST /process`) — expose structured output for other teams
7. `src/agent.py` + `src/api.py` (`POST /query`) — LLM agent query mode
8. `src/scheduler.py` — scheduled batch mode

---

## Output strategy

### Current
- **REST API**: other teams call `POST /process` directly and receive `list[ProcessedDocument]` in the response
- **Local file**: every run writes `output/processed_documents.json` for temporary inspection and debugging
  - `output/processed_documents.json` is gitignored at runtime; only `output/.gitkeep` is committed

### Future (not yet implemented)
- **Azure Blob output**: write processed results to a second container so other teams can read on their own schedule
- `src/writers.py` is designed with a `FileWriter` / `BlobWriter` abstraction so this can be added without restructuring `pipeline.py`

```python
# src/writers.py — interface
class OutputWriter(ABC):
    def write(self, docs: list[ProcessedDocument]) -> None: ...

class FileWriter(OutputWriter):      # implemented now
    ...

class BlobWriter(OutputWriter):      # TODO: implement when team needs it
    ...
```

`pipeline.py` accepts a `writer: OutputWriter` param (defaults to `FileWriter`) so the caller can swap in `BlobWriter` later with no changes to pipeline logic.
