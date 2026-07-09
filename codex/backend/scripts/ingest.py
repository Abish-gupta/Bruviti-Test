"""Dev CLI: ingest a PDF end-to-end and print stats.

Usage:  python scripts/ingest.py <path-to.pdf> [doc_id]
"""

import asyncio
import shutil
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import ensure_dirs
from app.ingestion.pipeline import ingest_document
from app.storage import db
from app.storage.files import DocWorkspace


async def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    pdf_path = Path(sys.argv[1])
    doc_id = sys.argv[2] if len(sys.argv) > 2 else f"doc_{uuid.uuid4().hex[:8]}"

    ensure_dirs()
    db.init_db()
    ws = DocWorkspace(doc_id).ensure()
    shutil.copyfile(pdf_path, ws.source_pdf)
    db.create_document(doc_id, pdf_path.name)

    print(f"Ingesting {pdf_path.name} as {doc_id}")
    stats = await ingest_document(doc_id, progress=lambda f, m: print(f"  [{f*100:5.1f}%] {m}"))
    print("\nSTATS:", stats)

    extract = ws.read_json(ws.extract_path)
    chunks = ws.read_json(ws.chunks_path)
    print(f"\n--- page 3 ({extract[2]['method']}) sample ---")
    print(extract[2]["text"][:400])
    print(f"\n--- chunk 0 (pages {chunks[0]['pages']}) sample ---")
    print(chunks[0]["text"][:300])
    print(f"\ndoc_id={doc_id}")


if __name__ == "__main__":
    asyncio.run(main())
