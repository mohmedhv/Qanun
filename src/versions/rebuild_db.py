"""Rebuild the shared database in a sibling temporary directory before replacing it."""
import argparse
import os
import tempfile
from pathlib import Path

if not __package__:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.structuring import build_db, chunks, supplemental_articles
from src.versions.load_versions import load
from src.versions.versions import DEFAULT_DB_PATH

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CHUNKS_PATH = ROOT / "data/processed/chunks.jsonl"


def rebuild(output=None, chunks_output=None):
    target = Path(output or DEFAULT_DB_PATH).resolve()
    if chunks_output is not None:
        chunks_target = Path(chunks_output).resolve()
    elif output is None or target == DEFAULT_DB_PATH.resolve():
        chunks_target = DEFAULT_CHUNKS_PATH
    else:
        chunks_target = None
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as directory:
        staging = Path(directory) / "qanun.db"
        staging_chunks = Path(directory) / "chunks.jsonl" if chunks_target else None
        build_db.main(staging)
        load(staging)
        supplemental_articles.load(staging)
        chunks.main(staging, staging_chunks)
        os.replace(staging, target)
        if chunks_target:
            chunks_target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(staging_chunks, chunks_target)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output")
    parser.add_argument("--chunks-output")
    args = parser.parse_args()
    rebuild(args.output, args.chunks_output)
