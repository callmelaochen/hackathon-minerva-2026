# Minerva 2026 — Data Processing Pipeline

Part of the **Fact-Verified Documentation Service** hackathon project. This service reads raw JSON document exports from Azure Blob Storage (Confluence pages, Jira tickets), normalizes them into a unified schema, enriches them with AI-generated summaries and keywords, and exposes the results three ways: a REST API, a CLI, and a natural-language agent.

---

## Prerequisites

- Python 3.11+
- Access to the `ecomsamplestorage` Azure storage account (ask the team for a SAS token)
- Access to the company LLM gateway (`llm-hub.docusignhq.com`) — get credentials from `settings.json` in your Claude Code config

---

## Setup

```bash
# 1. Clone and install dependencies
pip install -r requirements.txt

# 2. Create your .env file
cp .env.example .env
```

Open `.env` and fill in the required values:

```env
AZURE_STORAGE_ACCOUNT_URL=https://ecomsamplestorage.blob.core.windows.net
AZURE_CONTAINER_NAME=sample-rawdata
AZURE_SAS_TOKEN=<generate in Azure Portal — see below>

ANTHROPIC_API_KEY=<ANTHROPIC_AUTH_TOKEN from ~/.claude/settings.json>
ANTHROPIC_BASE_URL=https://llm-hub.docusignhq.com
ENRICHMENT_MODEL=claude-haiku-4-5-20251001
AGENT_MODEL=claude-sonnet-4-6

SCHEDULE_CRON=0 * * * *
OUTPUT_FILE_PATH=output/processed_documents.json
```

**Generating a SAS token:**
1. Go to [Azure Portal](https://portal.azure.com) → `ecomsamplestorage` → Containers → `sample-rawdata`
2. Click **Shared access tokens** in the left menu
3. Set permissions: **Read** + **List**
4. Set an expiry date (2+ weeks recommended)
5. Click **Generate SAS token and URL**, copy the token string

---

## Output Format

Every document — regardless of whether it came from Confluence or Jira — is returned as a `ProcessedDocument`:

```json
{
  "doc_id": "TICKET-1234",
  "source_type": "jira",
  "space_or_project": "PAY",
  "title": "Payment Service API Returns 500 Error on High Load",
  "content_text": "The Payment Service API is experiencing...",
  "summary": "A high-priority bug affecting the Payment Service API during peak hours...",
  "keywords": ["Payment Service", "500 error", "PostgreSQL", "connection pool", ...],
  "labels": ["production", "payment-service", "database"],
  "doc_type": "bug",
  "author": "Sarah Chen",
  "version": null,
  "created_at": "2026-05-15T14:23:45-04:00",
  "last_modified": "2026-05-28T09:12:33-04:00",
  "blob_name": "TICKET-1234.json",
  "processed_at": "2026-06-09T14:30:00-07:00"
}
```

`summary` and `keywords` are empty strings/arrays when `enrich=false` is used.

---

## Mode 1 — Talk to the Agent (Natural Language)

### Step 1 — Start the server

```bash
python -m uvicorn src.api:app --reload
```

The server starts at `http://localhost:8000`. You should see:
```
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

If port 8000 is taken, use `--port 8001` (or any free port) and replace `8000` in all examples below.

---

### Step 2 — Choose how to send messages

#### Option A — Browser UI (easiest, no setup)

Open `http://localhost:8000/docs` in your browser. This is the auto-generated interactive API docs.

1. Click **POST /query** → **Try it out**
2. In the request body, replace the example with:
   ```json
   { "question": "What files are available in Azure storage?" }
   ```
3. Click **Execute** and read the response below

#### Option B — PowerShell (Windows, no extra tools needed)

```powershell
Invoke-RestMethod -Method Post -Uri "http://localhost:8000/query" `
  -ContentType "application/json" `
  -Body '{"question": "What files are available in Azure storage?"}'
```

#### Option C — curl (Windows Command Prompt)

On Windows, use double quotes around the JSON and escape inner quotes with `\"`:

```cmd
curl -X POST http://localhost:8000/query -H "Content-Type: application/json" -d "{\"question\": \"What files are available in Azure storage?\"}"
```

#### Option D — curl (Git Bash / WSL)

```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"question": "What files are available in Azure storage?"}'
```

#### Option E — Python script

```python
import requests

def ask(question: str):
    r = requests.post("http://localhost:8000/query", json={"question": question})
    result = r.json()
    print(result["reply"])
    print("\nTools used:", [t["tool"] for t in result["tool_calls_made"]])

ask("What files are available in Azure storage?")
```

---

### Step 3 — What to ask

The agent understands natural language. Here are example messages grouped by what you want to do:

#### Discover what's in Azure storage

```
"What JSON files are available in Azure storage?"
"List all the documents in the blob container"
```

The agent calls `list_available_blobs` and tells you the filenames.

---

#### Process a specific document (parse + enrich + save)

```
"Process TICKET-1234.json for me"
"Process the auth-service-architecture.json file"
"Run the pipeline on notification-service-sla.json"
```

The agent runs the full pipeline: fetches the blob, parses it, calls Claude Haiku to generate a summary and keywords, saves the result to `output/processed_documents.json`, and confirms what was done.

```
"Process all files in Azure storage"
"Run the pipeline on everything"
```

The agent lists all blobs first, then processes each one.

#### Find by topic and process (compound query)

```
"Help me find all ACBM related files and process them"
"Find all payment-related documents and run the pipeline"
"Look for anything about authentication and process it"
```

The agent scans every blob's content for the keyword (`find_blobs_by_keyword`), then calls `process_blob` on each match. This works even if no documents have been processed yet.

---

#### Ask questions about a document's content

```
"What is the SLA uptime target for the notification service?"
"What programming language does the authentication service use?"
"What queues does the notification service use?"
"What is the retry policy for the notification service?"
"What are the known issues with the auth service?"
"What database does the payment service use?"
```

The agent fetches and reads the relevant document, then answers directly from its content.

---

#### Search across processed documents

> Note: search only works on documents that have already been processed and saved to `output/processed_documents.json`. Run `POST /process` or ask the agent to process all files first.

```
"Find all documents related to authentication"
"Show me all bug tickets"
"Which documents mention PostgreSQL?"
"Find all SLA documents"
"Show me all runbooks"
"Which docs are about the payment service?"
```

---

### Step 4 — Understanding the response

Every `/query` response has two fields:

```json
{
  "reply": "The SLA uptime target for the notification service is 99.9% monthly...",
  "tool_calls_made": [
    { "tool": "search_by_keyword", "input": { "keyword": "notification" } },
    { "tool": "get_processed_document", "input": { "blob_name": "notification-service-sla.json" } }
  ]
}
```

- **`reply`** — Claude's answer in plain readable text
- **`tool_calls_made`** — the sequence of tools Claude used to arrive at the answer; useful for debugging or understanding what data was accessed

The agent has five tools:

| Tool | Saves to output file? | Purpose |
|---|---|---|
| `list_available_blobs` | No | Lists all blob filenames in Azure |
| `find_blobs_by_keyword` | No | Scans all blob content in Azure for a keyword, returns matching filenames |
| `process_blob` | **Yes** | Full pipeline: parse + enrich + save |
| `get_processed_document` | No | Read-only fetch to answer a question |
| `search_by_keyword` | No | Keyword search across already-saved documents |

`find_blobs_by_keyword` vs `search_by_keyword`:
- Use `find_blobs_by_keyword` in queries like "find all X files and process" — scans raw Azure blobs directly, works even before anything is processed
- Use `search_by_keyword` implicitly when asking questions — faster, searches only the local output file

---

## Mode 2 — REST API

Start the server:

```bash
python -m uvicorn src.api:app --reload
# API available at http://localhost:8000
# Interactive docs at http://localhost:8000/docs
```

### `GET /health`

```bash
curl http://localhost:8000/health
# {"status": "ok"}
```

### `POST /process`

Process blobs and get back structured documents. Omit `blob_names` to process all.

```bash
# Process all blobs with enrichment
curl -X POST http://localhost:8000/process \
  -H "Content-Type: application/json" \
  -d '{}'

# Process specific blobs, skip LLM enrichment (faster)
curl -X POST http://localhost:8000/process \
  -H "Content-Type: application/json" \
  -d '{"blob_names": ["TICKET-1234.json", "notification-service-sla.json"], "enrich": false}'
```

Returns: `list[ProcessedDocument]`

### `POST /query`

Natural language interface — see **Mode 1** above.

---

## Mode 3 — CLI (On-Demand)

```bash
# Process all blobs
python scripts/run_once.py

# Process a specific blob
python scripts/run_once.py --blob TICKET-1234.json

# Skip LLM enrichment (faster, no summary/keywords)
python scripts/run_once.py --no-enrich

# Process one blob without enrichment
python scripts/run_once.py --blob auth-service-architecture.json --no-enrich
```

Output is printed as JSON to stdout and also written to `output/processed_documents.json`.

---

## Mode 4 — Scheduled Batch

Runs the full pipeline automatically on a cron schedule.

```bash
# Start scheduler (runs hourly by default)
python -m src.scheduler

# Run once immediately, then continue on schedule
python -m src.scheduler --run-now
```

The schedule is controlled by `SCHEDULE_CRON` in `.env` (standard 5-field cron format):

```env
SCHEDULE_CRON=0 * * * *      # every hour (default)
SCHEDULE_CRON=*/30 * * * *   # every 30 minutes
SCHEDULE_CRON=0 9 * * 1-5    # weekdays at 9am
```

Each run fetches all blobs from Azure, parses and enriches them, and merges the results into `output/processed_documents.json` (existing entries are updated by `doc_id`, not overwritten).

---

## Project Structure

```
src/
  models.py          ProcessedDocument (Pydantic schema)
  blob_client.py     Azure Blob Storage read layer
  parsers/
    confluence.py    Confluence page JSON → ProcessedDocument
    jira.py          Jira ticket JSON → ProcessedDocument
    gdocs.py         Google Docs stub (no sample yet)
  enricher.py        LLM enrichment: summary + keywords
  writers.py         FileWriter (now) + BlobWriter stub (future)
  pipeline.py        Orchestrates the full processing flow
  agent.py           Claude agent with tools
  api.py             FastAPI application
  scheduler.py       APScheduler cron runner
scripts/
  run_once.py        CLI entry point
output/
  processed_documents.json   Written at runtime (gitignored)
```

---

## For Teammates Integrating With This Service

Call `POST /process` to get structured documents:

```python
import requests

response = requests.post("http://localhost:8000/process", json={})
documents = response.json()  # list of ProcessedDocument dicts

for doc in documents:
    print(doc["doc_id"], doc["title"], doc["summary"])
```

Or use the agent endpoint to let Claude decide which documents are relevant to a query:

```python
response = requests.post("http://localhost:8000/query", json={
    "question": "Find all architecture documents for backend services"
})
print(response.json()["reply"])
```
