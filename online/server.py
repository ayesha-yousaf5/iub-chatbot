"""The website itself: the pages in web/ and the address the chat sends its questions to."""

import json
import os
import re
import threading
import time
from pathlib import Path

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

WEB = Path(__file__).with_name("web")
_engine = None
_lock = threading.Lock()


def engine():
    """Made once. The first visitor would wait for it, so it starts loading with the website."""
    global _engine
    with _lock:
        if _engine is None:
            from engine import Engine
            _engine = Engine(os.getenv("GROQ_API_KEY", ""), os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b"), int(os.getenv("AI_ANSWERS_PER_DAY", "60")))
    return _engine


PROGRAMME = re.compile(r"(BS|BSc|BBA|Doctor of) ?[A-Z(]")
BROKEN = {"BS Ed)", "BS or BSc", "BS Science or MSc"}       # pieces of table headings, not programmes
_facts = None


def facts() -> dict:
    """What the page shows: the fee of every programme with both groups, and the names of the scholarships."""
    global _facts
    if _facts is None:
        engine()                    # opens the knowledge first
        folder = Path(os.getenv("IUB_KB_DIR") or Path(__file__).resolve().parents[1] / "app" / "knowledge_base")
        found: dict[str, list] = {}
        for f in json.loads((folder / "fees.json").read_text(encoding="utf-8")):
            found.setdefault(f["program"], []).append({
                "group": f["group"].replace("-", " "), "tuition": f["tuition_fee"], "other": f["other_dues"],
                "first": f["total_1st_semester"], "later": f["total_other_semesters"],
            })
        names = [n for n, groups in found.items() if len(groups) == 2 and PROGRAMME.match(n) and n not in BROKEN]
        scholarships = json.loads((folder / "scholarships.json").read_text(encoding="utf-8"))
        _facts = {
            "programmes": [{"name": n, "groups": found[n]} for n in sorted(names)],
            "scholarships": [re.sub(r"\s*\(\s*(.+?)\s*\)", r" (\1)", s["name"]).strip() for s in scholarships],
        }
    return _facts


async def show_facts(request):
    return JSONResponse(await run_in_threadpool(facts), headers={"Cache-Control": "max-age=3600"})


class Pace:
    """At most this many questions a minute from everybody together, so nobody can block the small server."""

    def __init__(self, per_minute: int = 60):
        self.per_minute, self.times, self.lock = per_minute, [], threading.Lock()

    def free(self) -> bool:
        with self.lock:
            now = time.monotonic()
            self.times = [t for t in self.times if now - t < 60]
            if len(self.times) >= self.per_minute:
                return False
            self.times.append(now)
            return True


pace = Pace()


async def chat(request):
    try:
        if int(request.headers.get("content-length") or 0) > 8000:
            raise ValueError
        data = await request.json()
        question, last = data["question"].strip(), data.get("last") or ""
        if not 1 <= len(question) <= 300 or not isinstance(last, str) or len(last) > 700:
            raise ValueError
    except (ValueError, KeyError, TypeError, AttributeError):
        return JSONResponse({"detail": "Write a question of up to 300 characters."}, 400)
    if not pace.free():
        return JSONResponse({"detail": "Too many questions at once."}, 400)
    return JSONResponse(await run_in_threadpool(lambda: engine().answer(question, last)))


def website() -> Starlette:
    threading.Thread(target=engine, daemon=True).start()
    return Starlette(routes=[Route("/facts", show_facts), Route("/chat", chat, methods=["POST"]), Mount("/", StaticFiles(directory=WEB, html=True))])
