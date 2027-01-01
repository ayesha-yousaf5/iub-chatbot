"""The chatbot's knowledge is private. The repository only has it as one encrypted file, knowledge.locked.

The website opens it with KNOWLEDGE_KEY from its secrets. To lock changed knowledge again:
    python online/knowledge.py <folder with app/knowledge_base and online/data> <file with the key>
"""

import io
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

HERE = Path(__file__).resolve().parent
LOCKED = HERE / "knowledge.locked"
FACTS = ("admissions", "campuses", "faculties", "fees", "hostels", "people", "scholarships")
PASSAGES = ("chunks.json", "cleaned_documents.json", "vectors.npy")


def _key() -> str:
    try:
        import streamlit as st
        return str(st.secrets["KNOWLEDGE_KEY"]).strip()
    except Exception:                       # no secrets here, for example in the tests
        return os.getenv("KNOWLEDGE_KEY", "").strip()


def open_knowledge() -> bool:
    """Unpack the knowledge into a private temporary folder and tell the search code where it is."""
    key = _key()
    if LOCKED.exists() and key:
        try:
            data = Fernet(key.encode()).decrypt(LOCKED.read_bytes())
        except (InvalidToken, ValueError):
            raise RuntimeError("KNOWLEDGE_KEY does not fit knowledge.locked.") from None
        folder = Path(tempfile.mkdtemp(prefix="iub_"))      # only this user may read it
        with zipfile.ZipFile(io.BytesIO(data)) as packed:
            packed.extractall(folder)
        os.environ["IUB_DATA_DIR"], os.environ["IUB_KB_DIR"] = str(folder / "data"), str(folder / "facts")
        print("Knowledge opened from the locked file")
        return True
    if not (HERE / "data" / "chunks.json").exists():
        raise RuntimeError("KNOWLEDGE_KEY is missing. Add it to the secrets of the app.")
    os.environ["IUB_DATA_DIR"] = str(HERE / "data")
    return False


def lock(source: Path, key: str):
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as z:
        for name in FACTS:
            z.write(source / "app" / "knowledge_base" / f"{name}.json", f"facts/{name}.json")
        for name in PASSAGES:
            z.write(source / "online" / "data" / name, f"data/{name}")
    LOCKED.write_bytes(Fernet(key.encode()).encrypt(packed.getvalue()))
    print(f"{LOCKED.name}: {LOCKED.stat().st_size // 1024} KB")


if __name__ == "__main__":
    lock(Path(sys.argv[1]), re.search(r"[\w-]{43}=", Path(sys.argv[2]).read_text(encoding="utf-8"))[0])
