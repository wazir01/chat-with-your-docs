"""Command-line ingestion — an alternative to the Streamlit uploader.

Usage:
    python ingest.py                 # ingest everything in ./data
    python ingest.py file1.pdf ...   # ingest specific files
"""

import sys
from pathlib import Path

from rag import RAGEngine

SUPPORTED = {".pdf", ".txt", ".md"}


def main() -> None:
    engine = RAGEngine()
    paths = sys.argv[1:] or [
        str(p) for p in Path("data").glob("*") if p.suffix.lower() in SUPPORTED
    ]
    if not paths:
        print("Nothing to ingest. Put files in ./data or pass paths as arguments.")
        return

    total = 0
    for p in paths:
        n = engine.ingest_file(p)
        total += n
        print(f"  {p}: {n} chunks")
    print(f"\nDone. Added {total} chunks. Collection now holds {engine.count()}.")


if __name__ == "__main__":
    main()
