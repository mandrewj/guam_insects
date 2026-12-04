"""Read and check a key file (the format is in keys/__init__.py); resolve names to the portal."""

import json
import re
from pathlib import Path

from .. import config

GUAM = "GU"
GUAM_MARK = "\u25cf"       # a black circle after the name
ITALIC_RANKS = {"genus", "subgenus", "species", "subspecies", "variety", "form"}


class KeyError_(ValueError):
    pass


def keys_dir() -> Path:
    """keys/ beside private.nosync, not in it: iCloud backs it up; .gitignore keeps it out of git."""
    return config.PRIVATE_DIR.parent / "keys"


def out_dir(doc_id: str) -> Path:
    """The working folder for one paper (key.json, figures, page renders), deleted when done."""
    return keys_dir() / doc_id


def load(path: Path) -> dict:
    spec = json.loads(Path(path).read_text(encoding="utf-8"))
    for k in ("doc_id", "title", "keys"):
        if k not in spec:
            raise KeyError_(f"{path}: no {k!r}")
    return spec


class Names:
    """Taxon ids -> the portal's current name, rank and parent (synonyms followed), and which
    taxa are recorded from Guam."""

    def __init__(self, ds):
        self.rows = {r["id"]: r for r in ds["taxa"]}
        self.kids: dict[str, list[dict]] = {}
        for r in ds["taxa"]:
            if r["status"] != "synonym" and r["hidden"] != "yes":
                self.kids.setdefault(r["parent_id"], []).append(r)
        self.guam = self._guam(ds)

    def _guam(self, ds) -> set[str]:
        """Accepted ids recorded from Guam, as the site counts it (GBIF and iNaturalist records,
        literature records other than mentions, editors' 'present' tags), with their parents:
        a genus is marked when any of its species is."""
        from .. import geo
        seen = set()
        for r in ds["records"]:
            if r["area"] == GUAM and r["source"] in ("gbif", "inat") and int(r["records"] or 0):
                seen.add(r["taxon_id"])
        for r in ds["literature"]:
            if r["kind"] != "mention" and GUAM in [a.strip() for a in r["areas"].split("|")]:
                seen.add(r["taxon_id"])
        for r in ds["distribution"]:
            if (r["status"] or "present") == "present" and geo.place_area(r["place"]) == GUAM:
                seen.add(r["taxon_id"])
        out: set[str] = set()
        for tid in seen:
            out.update(self.lineage(tid))
        return out

    def on_guam(self, lead: dict) -> bool:
        """A lead or figure's taxon is recorded from Guam (a name the portal lacks: when the key
        file says so, from the paper's localities)."""
        if "taxon" in lead:
            r = self.accepted(lead["taxon"])
            return bool(r and r["id"] in self.guam)
        return bool(lead.get("guam"))

    def accepted(self, tid: str) -> dict | None:
        r = self.rows.get(tid)
        seen = set()
        while r is not None and r["status"] == "synonym" and r["id"] not in seen:
            seen.add(r["id"])
            r = self.rows.get(r["accepted_id"])
        return r

    def lineage(self, tid: str) -> list[str]:
        """The taxon's id and those of its parents (accepted names)."""
        out, r = [], self.accepted(tid)
        while r is not None and r["id"] not in out:
            out.append(r["id"])
            r = self.accepted(r["parent_id"]) if r["parent_id"] else None
        return out

    def descendants(self, tid: str, rank: str) -> list[dict]:
        out, stack = [], [tid]
        while stack:
            for k in self.kids.get(stack.pop(), []):
                if k["rank"].lower() == rank.lower():
                    out.append(k)
                stack.append(k["id"])
        return out


def label(names: Names, lead: dict) -> tuple[str, bool, str]:
    """(name shown, italic?, 'as' note) for a lead's terminal taxon."""
    if "taxon" in lead:
        r = names.accepted(lead["taxon"])
        if r is None:
            return lead.get("as", lead["taxon"]), False, ""
        shown = r["name"]
        printed = lead.get("as", "")
        note = printed if printed and _plain(printed) != _plain(shown) else ""
        return shown, r["rank"].lower() in ITALIC_RANKS, note
    name = lead.get("name", "")
    italic = bool(re.match(r"^[A-Z][a-z]+( \([A-Z][a-z]+\))?( [a-z\-]+)*( sp\.?| spp\.?)?$", name)) \
        and not re.search(r"(ini|inae|idae|oidea)$", name.split()[0])
    return name, italic, ""


def _plain(s: str) -> str:
    return re.sub(r"[^a-z]", "", s.lower())


def check(ds, spec: dict, figures: dict | None = None) -> tuple[list[str], list[str]]:
    """(errors that stop a build, warnings Claude should weigh: mostly the portal's taxa a key
    does not reach, for the key's 'issues' note)."""
    names = Names(ds)
    errors, warns = [], []
    figs = spec.get("figures", {})
    for fid, f in figs.items():
        base = out_dir(f.get("doc_id") or spec["doc_id"]) / "figures"
        if not f.get("file") or not (base / f["file"]).exists():
            errors.append(f"figure {fid}: no file {f.get('file')!r} in {base}")
        c = f.get("crop")
        if c is not None and not (isinstance(c, list) and len(c) == 4
                                  and 0 <= c[0] < c[2] <= 1 and 0 <= c[1] < c[3] <= 1):
            errors.append(f"figure {fid}: crop must be [x0, y0, x1, y1] as fractions, x0 < x1, y0 < y1")
        if f.get("taxon") and names.accepted(f["taxon"]) is None:
            errors.append(f"figure {fid}: unknown taxon {f['taxon']}")
    nkeys = len(spec["keys"])
    reached_all: set[str] = set()
    for ki, key in enumerate(spec["keys"], 1):
        where = f"key {ki} ({key.get('title', '')})"
        couplets = key.get("couplets", [])
        if not couplets:
            errors.append(f"{where}: no couplets")
            continue
        nums = [c.get("n") for c in couplets]
        if len(set(nums)) != len(nums):
            errors.append(f"{where}: couplet numbers repeat")
        by_n = {c.get("n"): c for c in couplets}
        reached: dict = {}
        keyed: set[str] = set()
        for c in couplets:
            leads = c.get("leads", [])
            if len(leads) < (1 if c.get("incomplete") else 2):
                errors.append(f"{where}: couplet {c.get('n')} has {len(leads)} lead(s)"
                              + ("" if c.get("incomplete") else " (mark it \"incomplete\" if the original is)"))
            for li, lead in enumerate(leads, 1):
                ends = [k for k in ("to", "taxon", "name", "key", "tribe") if k in lead]
                if not ends or ("to" in lead and len(ends) > 1) or ("taxon" in lead and "name" in lead):
                    errors.append(f"{where}: couplet {c.get('n')} lead {li} ends in {ends or 'nothing'} "
                                  "(to alone, or any of tribe / taxon or name / key)")
                    continue
                if not lead.get("text", "").strip():
                    errors.append(f"{where}: couplet {c.get('n')} lead {li} has no text")
                if "to" in lead:
                    if lead["to"] not in by_n and lead["to"] not in key.get("missing", []):
                        errors.append(f"{where}: couplet {c.get('n')} goes to missing {lead['to']}")
                    reached.setdefault(lead["to"], []).append(c.get("n"))
                if "taxon" in lead:
                    r = names.accepted(lead["taxon"])
                    if r is None:
                        errors.append(f"{where}: couplet {c.get('n')}: unknown taxon {lead['taxon']}")
                    else:
                        keyed.update(names.lineage(r["id"]))      # a subspecies reaches its species
                        reached_all.update(names.lineage(r["id"]))
                if "key" in lead and not (isinstance(lead["key"], int) and 1 <= lead["key"] <= nkeys):
                    errors.append(f"{where}: couplet {c.get('n')} points at key {lead['key']}")
                for fid in lead.get("figs", []):
                    if fid not in figs:
                        errors.append(f"{where}: couplet {c.get('n')} cites figure {fid}, not listed")
        first = couplets[0].get("n")
        for c in couplets[1:]:
            n = c.get("n")
            if n not in reached:
                errors.append(f"{where}: couplet {n} is never reached")
            elif len(reached[n]) > 1:
                warns.append(f"{where}: couplet {n} is reached from {reached[n]}")
            elif c.get("from") not in (None, reached[n][0]):
                warns.append(f"{where}: couplet {n} says from {c['from']}, is reached from {reached[n][0]}")
        if first in reached:
            errors.append(f"{where}: the first couplet is reached from {reached[first]} (a loop)")
        if not key.get("pages") and not key.get("pdf_pages"):
            errors.append(f"{where}: no page reference")
        group, rank = key.get("group"), key.get("rank")
        if group:
            g = names.accepted(group)
            if g is None:
                errors.append(f"{where}: unknown group {group}")
            elif rank:
                missing = [r for r in names.descendants(g["id"], rank) if r["id"] not in keyed]
                if missing:
                    warns.append(f"{where}: the portal has {len(missing)} {rank} under {g['name']} "
                                 f"that the key does not reach: "
                                 + ", ".join(sorted(f"{r['name']} {r['id']}" for r in missing)))
    group, ranks = spec.get("group"), spec.get("ranks", [])
    if group and names.accepted(group):
        g = names.accepted(group)
        for rank in ranks:
            missing = [r for r in names.descendants(g["id"], rank) if r["id"] not in reached_all]
            if missing:
                warns.append(f"the whole file: the portal has {len(missing)} {rank} under {g['name']} "
                             "that no key reaches: "
                             + ", ".join(sorted(f"{r['name']} {r['id']}" for r in missing)))
    return errors, warns
