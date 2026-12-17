"""Knowledge: the organisers' four documents as searchable passages.

Nothing is fetched live. Each passage carries its document, its section and the document's effective date, so an
answer can name where it came from. Search is SQLite full text (bm25), so there is nothing extra to run on the
laptop. The model writes queries in English; if the documents do not cover a question the search returns nothing
and the agent says so.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from ..textutil import nfc

_STOP = {"the", "a", "an", "of", "for", "to", "is", "are", "what", "which", "how", "much", "does", "do", "i", "me", "my",
         "and", "or", "in", "on", "at", "with", "about", "can", "get", "will", "be", "this", "that", "it", "you", "your"}
_DATE = re.compile(r"effective\s*(?:from|date|on)?\s*[:\-]?\s*(\d{1,2}[\s./-]+[A-Za-z]{3,9}[\s./-]+\d{4}|\d{1,2}[./-]\d{1,2}[./-]\d{4})", re.I)


@dataclass
class Passage:
    doc: str
    section: str
    effective: str | None
    text: str

    def as_dict(self) -> dict:
        return {"document": self.doc, "section": self.section, "effective_date": self.effective, "text": self.text}


def chunk(text: str, max_chars: int = 700) -> list[tuple[str, str]]:
    """Split text into (section, body) chunks along headings and paragraphs."""
    section = ""
    chunks: list[tuple[str, str]] = []
    buf: list[str] = []
    size = 0

    def flush():
        nonlocal buf, size
        if buf:
            chunks.append((section, " ".join(buf).strip()))
        buf, size = [], 0

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        looks_heading = len(line) < 70 and not line.endswith((".", ",")) and (line.isupper() or re.match(r"^(\d+[.)]|[A-Z][A-Za-z &/-]+:?$)", line))
        if looks_heading and len(line.split()) <= 8:
            flush()
            section = line.rstrip(":")
            continue
        if size + len(line) > max_chars:
            flush()
        buf.append(line)
        size += len(line)
    flush()
    return [(s, b) for s, b in chunks if len(b) > 20]


class Knowledge:
    def __init__(self, path: str = ":memory:") -> None:
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS passages USING fts5(text, doc UNINDEXED, section UNINDEXED, effective UNINDEXED, tokenize='unicode61')")
        self.db.commit()

    def count(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM passages").fetchone()[0]

    def documents(self) -> list[str]:
        return [r[0] for r in self.db.execute("SELECT DISTINCT doc FROM passages ORDER BY doc")]

    def add_document(self, doc: str, text: str, effective: str | None = None) -> int:
        text = nfc(text)
        eff = effective
        if eff is None:
            m = _DATE.search(text[:4000]) or _DATE.search(doc)
            eff = m.group(1).strip() if m else None
        n = 0
        for section, body in chunk(text):
            self.db.execute("INSERT INTO passages(text,doc,section,effective) VALUES (?,?,?,?)", (body, doc, section, eff))
            n += 1
        self.db.commit()
        return n

    def load_dir(self, folder: str | Path) -> int:
        total = 0
        for p in sorted(Path(folder).glob("*")):
            if p.suffix.lower() == ".pdf":
                from pypdf import PdfReader
                text = "\n".join((page.extract_text() or "") for page in PdfReader(str(p)).pages)
            elif p.suffix.lower() in (".txt", ".md"):
                text = p.read_text(encoding="utf-8")
            else:
                continue
            total += self.add_document(p.stem, text)
        return total

    def search(self, query: str, k: int = 3) -> list[Passage]:
        words = [w for w in re.findall(r"[\w%.]+", nfc(query).lower()) if w not in _STOP and len(w) > 1]
        if not words:
            return []
        q = " OR ".join(f'"{w.replace(chr(34), "")}"' for w in words)
        try:
            rows = self.db.execute(
                "SELECT text, doc, section, effective FROM passages WHERE passages MATCH ? ORDER BY bm25(passages) LIMIT ?", (q, k)).fetchall()
        except sqlite3.OperationalError:
            return []
        return [Passage(doc=r[1], section=r[2], effective=r[3], text=r[0]) for r in rows]
