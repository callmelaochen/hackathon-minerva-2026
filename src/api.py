from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from src.models import ProcessedDocument
from src.pipeline import run_pipeline

app = FastAPI(title="Minerva Data Pipeline", version="0.1.0")


class ProcessRequest(BaseModel):
    blob_names: list[str] | None = None
    enrich: bool = True


class QueryRequest(BaseModel):
    question: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/process", response_model=list[ProcessedDocument])
def process(request: ProcessRequest = ProcessRequest()):
    try:
        return run_pipeline(blob_names=request.blob_names, enrich=request.enrich)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/query")
def query(request: QueryRequest):
    from src.agent import run_agent
    try:
        return run_agent(request.question)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
