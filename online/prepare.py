"""Makes online/data from app/processed_data. Run after `python -m rag.ingest`:  python online/prepare.py

Private mobile numbers and private email addresses of staff are taken out. Office lines, the
helpline and @iub.edu.pk addresses stay.
"""

import json
import re
from pathlib import Path

import numpy as np
from fastembed import TextEmbedding

from vectors import DATA, MODEL, embed

PROCESSED = Path(__file__).resolve().parents[1] / "app" / "processed_data"
STAFF = "faculty and departments"
MOBILE = re.compile(r"(?<!\d)(?:\+?92|0092|0)[\s\-().]*3\d{2}[\s\-().]*\d{3}[\s\-]*\d{4}(?!\d)")
EMAIL = re.compile(r"[\w.+\-]+@(?!(?:[\w\-]+\.)*iub\.edu\.pk)[\w\-]+(?:\.[\w\-]+)+", re.I)


def without_private_contacts(text: str) -> str:
    return EMAIL.sub("(not shown)", MOBILE.sub("(not shown)", text))


def main():
    DATA.mkdir(exist_ok=True)
    chunks = json.loads((PROCESSED / "chunks.json").read_text(encoding="utf-8"))
    for chunk in chunks:
        chunk["file_path"] = ""         # it holds a folder of the computer
        if chunk["category"] == STAFF:
            chunk["text"] = without_private_contacts(chunk["text"])
    documents = json.loads((PROCESSED / "cleaned_documents.json").read_text(encoding="utf-8"))
    needed = [{**d, "file_path": ""} for d in documents if d["source"] in ("history.docx", "transport.txt", "contact .docx")]

    (DATA / "chunks.json").write_text(json.dumps(chunks, ensure_ascii=False, indent=1), encoding="utf-8")
    (DATA / "cleaned_documents.json").write_text(json.dumps(needed, ensure_ascii=False, indent=1), encoding="utf-8")
    np.save(DATA / "vectors.npy", embed(TextEmbedding(MODEL), [c["text"] for c in chunks]).astype(np.float16))
    print(f"{len(chunks)} passages, {len(needed)} documents")


if __name__ == "__main__":
    main()
