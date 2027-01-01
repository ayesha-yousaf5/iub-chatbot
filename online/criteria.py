"""Finds the sentences about the admission to one programme.

The document names many programmes in one paragraph, so a search by meaning often brings the wrong paragraph.
"""

import json
import os
import re
from pathlib import Path

ASKS = re.compile(r"\b(admissions?|admitted|criteri\w+|eligib\w+|requirements?|required?|merit|apply|get in|dakhl\w+|chahiy?e)\b", re.I)
OTHER = re.compile(r"\b(fees?|dues|scholarships?|ph\.? ?d|m\.? ?phil|msc|m\.sc|ms|ma|last date|deadline|when|procedure|documents?|how (?:do|can|to))\b", re.I)
LEVEL = r"(?:Generic BSN|BSc?\.?Ed\b|BSc?\b(?! or)|BBA\b|B\.Ed\b|M\.Ed\b|MFA\b|LLB\b|Pharm-D\b|Doctor of|Bachelor (?:of|in)|(?:Livestock )?Diploma\b(?: in\b)?)"
OFFERS = re.compile(r"\b(?:offers|including|admits students to)\b")
ENDS = re.compile(r"\b(?:requir\w+|for (?:candidates|applicants|which)|to (?:applicants|students|candidates)|open to|under|on the same)\b")
NAME = re.compile(LEVEL + r"(?: \((?:Hons|CS|IS)\))?(?:(?!,|;|\(| and (?:(?:the|a)\b|" + LEVEL + r")|(?:, )?(?:both|all)\b).)*")
SAME = {                                    # other spellings of the same word
    "archeology": "archaeology", "saraiki": "siraiki", "fiqha": "fiqh", "maths": "mathematics", "math": "mathematics", "cs": "computer science",
    "it": "information technology", "ai": "artificial intelligence", "se": "software engineering", "ds": "data science", "iot": "internet things",
    "ir": "international relations", "dpt": "physical therapy", "dvm": "veterinary medicine", "pharmacy": "pharm", "pharmd": "pharm", "bsn": "nursing",
    "bscs": "computer science", "bsit": "information technology", "bsai": "artificial intelligence", "bsse": "software engineering", "llb": "law",
}
SMALL = set("bs bsc b sc hons generic doctor of bachelor in and the a an for with after years year program programme degree studies study specialization specializations comparative d is s".split())
ALSO_CALLED = {                             # name in the fee list: name in the admission document
    "English Language & Literature": "English Literature", "English Language Teaching": "English Language Teaching & Linguistics",
    "Physical Education & Sports Sciences": "Physical Education", "Information Security": "Information and Cyber Security",
    "Computer Engineering": "Computer Systems Engineering", "Translation & Interpretation": "Translation",
    "Islamic Studies Fiqh & Sharia": "Islamic Studies Sharia", "Islamic Studies World Religions": "Islamic Studies World Religion and Interfaith Harmony",
}


def words(text: str) -> frozenset:
    text = re.sub(r"\bb\.?ed\b", "bed", re.sub(r"\bbs\.?ed\b", "bsed", re.sub(r"\bm\.ed\b", "med", text.lower())))
    short = re.search(r"nurs|bsn", text) and re.search(r"\b2[ -]years?", text)        # another programme than the 4 years of nursing
    text = text.replace("pharm-d", "pharm").replace("bs (is)", "information systems").replace("bs (it)", "it")
    found = []
    for w in re.findall(r"[a-z]+", text):
        if w != "it" or re.search(r"\bbs ?\(?it\b", text):       # "it" is mostly just a small word
            found += SAME.get(w, w).split()
    found = {re.sub(r"(?<=[a-z]{3})s$", "", w) for w in found if w not in SMALL}
    return frozenset((found - {"education"} if "bba" in found else found) | ({"twoyear"} if short else set()))


def joined(pieces: list[str]) -> str:
    """The document again from its pieces. A piece can start with the last words of the one before it."""
    text = ""
    for piece in pieces:
        shared = next((n for n in range(min(len(piece), len(text)), 2, -1) if text.endswith(piece[:n])), 0)
        text += piece[shared:] if shared or piece.startswith(".") else "\n" + piece
    return text


class Criteria:
    def __init__(self):
        folder = Path(os.getenv("IUB_KB_DIR") or Path(__file__).resolve().parents[1] / "app" / "knowledge_base")
        chunks = json.loads((Path(os.environ["IUB_DATA_DIR"]) / "chunks.json").read_text(encoding="utf-8"))
        pieces = [c for c in chunks if c["source"].lower().startswith("admissions_criteria")]
        self.source, text = pieces[0]["source"], joined([c["text"] for c in pieces])
        self.rows = [s.strip() for line in text.split("\n") if line.strip().endswith(".") and not line.startswith("Note")
                     for s in re.split(r"(?<=[^(][^(]\.) +(?=[A-Z])", line)]
        self.names: dict[frozenset, list[int]] = {}         # words of a programme: the sentences that offer it
        for i, text in enumerate(self.rows):
            for part in OFFERS.split(text)[1:]:
                for m in NAME.finditer(ENDS.split(part)[0]):
                    if words(m[0]):
                        self.names.setdefault(words(m[0]), []).append(i)
        self.names[words("BBA")] = [i for i, t in enumerate(self.rows) if re.search(r"offers BBA (?:\(Hons\) )?for", t)]
        self.only_fees = {words(f["program"]): f["program"] for f in json.loads((folder / "fees.json").read_text(encoding="utf-8"))
                          if re.match(r"(BS|BSc|BBA|Doctor of) ?[A-Z(]", f["program"])}
        for fee_name, name in ALSO_CALLED.items():
            self.names[words(fee_name)] = self.names[words(name)]
        for name in self.names:
            self.only_fees.pop(name, None)
        self.only_fees.pop(frozenset(), None)

    def find(self, question: str) -> dict | None:
        """{"text": the sentences} or {"missing": programme}. None if this is not about the criteria of one programme."""
        if not ASKS.search(question) or OTHER.search(question):
            return None
        asked = words(question)
        fits = [name for name in [*self.names, *self.only_fees] if name <= asked]
        if not fits:
            return None
        best = max(fits, key=len)           # "Home Economics" and not "Economics"
        if best in self.only_fees:
            return {"missing": self.only_fees[best]}
        return {"text": " ".join(dict.fromkeys(self.rows[n] for i in self.names[best] for n in self._together(i))), "source": self.source}

    def _together(self, i: int) -> list[int]:
        """The sentence, what follows about it, and the programme before it if it only says "the same criteria"."""
        last = i
        while last + 1 < len(self.rows) and not OFFERS.search(self.rows[last + 1]):
            last += 1
        found = list(range(i, last + 1))
        if re.search(r"same (?:eligibility|admission|criteria)", self.rows[i]) and "requiring" not in self.rows[i] and i:
            first = i - 1
            while first and not OFFERS.search(self.rows[first]):
                first -= 1
            found = self._together(first) + found
        return found
