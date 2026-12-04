"""Where a document's keys are, and its printed page numbers (scans often lose pages)."""

import re
from pathlib import Path

from .. import config
from ..literature import text

COUPLET = re.compile(r"^\s{0,12}(\d{1,3})\s*(\(\d{1,3}\))?\s*[.,]\s+\S")
LEADER = re.compile(r"(\.\s?){4,}\s*\S+\s*$")
HEADING = re.compile(r"bestimmungstabelle|tabelle der|key to|clef des|tableau|chave", re.I)
FOLIO = re.compile(r"(?:^|[\s:;'.,])(\d{1,4})(?=\s|$)")


def ensure_text(ds, doc_id: str) -> list[dict]:
    """The document's pages, extracting the text first if this machine has not."""
    row = next((d for d in ds["documents"] if d["doc_id"] == doc_id), None)
    if row is None or not row["file"]:
        raise ValueError(f"no library file for {doc_id}")
    digest = text.digest_of(row["file"])
    if not digest:
        pdf = config.LITERATURE_DIR / row["file"]
        digest, _ = text.extract(pdf, row["file"])
        text.remember(row["file"], pdf, digest)
    return list(text.pages(digest))


def pdf_path(ds, doc_id: str) -> Path:
    row = next(d for d in ds["documents"] if d["doc_id"] == doc_id)
    return config.LITERATURE_DIR / row["file"]


def printed(pages: list[dict]) -> dict[int, int | None]:
    """PDF page -> printed page, from the folio in each page's first lines. A folio counts
    only when another page agrees with its offset (printed - PDF page); the rest are filled in
    from the nearest trusted neighbours, or left None where a gap makes that unsafe."""
    raw: dict[int, int] = {}
    for p in pages:
        head = " ".join(p["text"].strip().splitlines()[:2])
        head = head.replace("\u00b0", "0")
        head = re.sub(r"(Vol|No|Nr|Bd|Heft)\.?\s*\d+", " ", head, flags=re.I)
        head = re.sub(r"\b(1[89]\d\d|20[0-3]\d)\b", " ", head)          # years
        head = re.sub(r"(?<=\d) (?=\d\b)", "", head)                      # "21 3" -> 213
        nums = [int(n) for n in FOLIO.findall(head)]
        if nums:
            raw[p["page"]] = max(nums)
    offsets = [f - n for n, f in raw.items()]
    trusted = {n: f for n, f in raw.items() if offsets.count(f - n) >= 2}
    for n, f in sorted(raw.items()):            # a lone folio that fits between its neighbours
        if n in trusted:
            continue
        lo = max((k for k in trusted if k < n), default=None)
        hi = min((k for k in trusted if k > n), default=None)
        if ((lo is None or f >= trusted[lo] + n - lo)
                and (hi is None or f <= trusted[hi] - (hi - n))):
            trusted[n] = f
    out: dict[int, int | None] = {}
    known = sorted(trusted)
    for p in pages:
        n = p["page"]
        if n in trusted:
            out[n] = trusted[n]
            continue
        lo = max((k for k in known if k < n), default=None)
        hi = min((k for k in known if k > n), default=None)
        guess = None
        if lo is not None and hi is not None:
            if trusted[hi] - trusted[lo] == hi - lo:
                guess = trusted[lo] + n - lo
        elif lo is not None:
            guess = trusted[lo] + n - lo
        elif hi is not None:
            guess = trusted[hi] - (hi - n)
        out[n] = guess
    return out


def gaps(folios: dict[int, int | None]) -> list[dict]:
    """Where printed pages are missing: between two PDF pages with known folios, the printed
    pages run further than the PDF pages do."""
    out, prev = [], None
    for n in sorted(folios):
        f = folios[n]
        if f is None:
            continue
        if prev is not None and f - prev[1] > n - prev[0]:
            out.append({"pdf_after": prev[0], "printed_after": prev[1], "pdf_before": n,
                        "printed_before": f, "missing": (f - prev[1]) - (n - prev[0])})
        prev = (n, f)
    return out


def find(pages: list[dict]) -> list[dict]:
    """Pages that look like keys: couplet lines (a number, maybe '(n)', then text) and lead
    lines ending in dot leaders, or a key heading."""
    out = []
    for p in pages:
        lines = p["text"].splitlines()
        couplets = sum(bool(COUPLET.match(x)) for x in lines)
        leaders = sum(bool(LEADER.search(x)) for x in lines)
        heads = [x.strip() for x in lines if HEADING.search(x)]
        if heads or (couplets >= 2 and leaders >= 2):
            out.append({"page": p["page"], "couplets": couplets, "leaders": leaders,
                        "headings": heads})
    return out
