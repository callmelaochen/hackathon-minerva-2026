import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.pipeline import run_pipeline


def main():
    parser = argparse.ArgumentParser(description="Process blobs from Azure storage")
    parser.add_argument("--blob", help="Specific blob name to process (default: all)")
    parser.add_argument("--no-enrich", action="store_true", help="Skip LLM enrichment")
    args = parser.parse_args()

    blob_names = [args.blob] if args.blob else None
    docs = run_pipeline(blob_names=blob_names, enrich=not args.no_enrich)

    print(json.dumps([doc.model_dump(mode="json") for doc in docs], indent=2, default=str))
    print(f"\nProcessed {len(docs)} document(s), written to output/processed_documents.json", file=sys.stderr)


if __name__ == "__main__":
    main()
