"""A printable checklist (Word, and a PDF beside it) of the species of one group recorded from the
Mariana Islands (Guam and the CNMI), drawn from the dataset: superfamilies in phylogenetic order,
then families, genera and species alphabetically; Guam records marked; for each species its
islands, the rest of Micronesia, nativity, the kinds of evidence, the names the region's
literature printed it under and a short citation of every document in the library that treats it.

    uv run guaminsects checklist [--group Coleoptera] [--family Tenebrionidae] [--pdf]

Output goes to checklists/ (git-ignored; iCloud backs it up). Nothing in it is quoted from a
document: names, citations and counts only.
"""

import datetime
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from . import config, geo

MARIANAS = ("GU", "MP")
GUAM_MARK = "●"
OTHER_AREAS = {"PW": "Palau", "FM": "FSM", "MH": "Marshalls"}
# Islands south to north; "Northern Islands (CNMI)" is GBIF's catch-all for the northern chain.
ISLAND_ORDER = ["Guam", "Rota", "Aguijan", "Tinian", "Saipan", "Farallon de Medinilla", "Anatahan",
                "Sarigan", "Guguan", "Alamagan", "Pagan", "Agrihan", "Asuncion", "Maug", "Uracas",
                "Northern Islands (CNMI)"]
ISLAND_SHORT = {"Northern Islands (CNMI)": "northern islands", "Farallon de Medinilla": "FDM"}

# Each group's superfamilies in phylogenetic order, with the suborder or infraorder they belong
# to, the superfamily of families the portal gives none, the sentence and references that say
# where the order comes from, and common names too general to print.
CLASSIFICATIONS = {
    # Bouchard et al. (2011, ZooKeys 88), with the portal's (Catalogue of Life) newer
    # superfamilies put where their families stood there: Clamboidea beside Scirtoidea,
    # Dryopoidea in Byrrhoidea's place, and Erotyloidea, Nitiduloidea and Coccinelloidea
    # (Robertson et al. 2015) beside Cucujoidea.
    "Coleoptera": {
        "order": [
            ("Archostemata", ["Cupedoidea"]),
            ("Myxophaga", ["Lepiceroidea", "Sphaeriusoidea"]),
            ("Adephaga", ["Caraboidea", "Dytiscoidea"]),
            ("Polyphaga", [
                "Hydrophiloidea", "Histeroidea", "Staphylinoidea", "Scarabaeoidea", "Scirtoidea",
                "Clamboidea", "Dascilloidea", "Buprestoidea", "Byrrhoidea", "Dryopoidea",
                "Elateroidea", "Derodontoidea", "Bostrichoidea", "Lymexyloidea", "Cleroidea",
                "Erotyloidea", "Nitiduloidea", "Cucujoidea", "Coccinelloidea", "Tenebrionoidea",
                "Chrysomeloidea", "Curculionoidea"]),
        ],
        "families": {
            "Carabidae": "Caraboidea", "Trachypachidae": "Caraboidea", "Gyrinidae": "Dytiscoidea",
            "Haliplidae": "Dytiscoidea", "Noteridae": "Dytiscoidea", "Dytiscidae": "Dytiscoidea",
            "Aderidae": "Tenebrionoidea", "Bruchidae": "Chrysomeloidea",
            "Melolonthidae": "Scarabaeoidea", "Cybocephalidae": "Nitiduloidea",
            "Propalticidae": "Cucujoidea", "Rhipiceridae": "Dascilloidea"},
        "sentence": "Superfamilies follow Bouchard et al. (2011), with the portal's newer "
                    "superfamilies (Clamboidea, Dryopoidea, Erotyloidea, Nitiduloidea, "
                    "Coccinelloidea) where their families stood there.",
        "references": [
            ("Bouchard et al. 2011", "Bouchard, P., Bousquet, Y., Davies, A.E., Alonso-Zarazaga, "
             "M.A., Lawrence, J.F., et al. 2011. Family-group names in Coleoptera (Insecta). "
             "ZooKeys 88: 1–972.")],
        "generic": {"beetle"},
    },
    # Forero (2008) for the suborders and the Sternorrhyncha and Auchenorrhyncha; Schuh &
    # Weirauch (2020) for the infraorders and superfamilies of the Heteroptera; the portal's
    # (Catalogue of Life) split of the Fulgoroidea (Delphacoidea, Meenoploidea) first among the
    # planthoppers.
    "Hemiptera": {
        "order": [
            ("Sternorrhyncha", ["Psylloidea", "Aleyrodoidea", "Aphidoidea", "Coccoidea"]),
            ("Auchenorrhyncha: Fulgoromorpha", ["Delphacoidea", "Meenoploidea", "Fulgoroidea"]),
            ("Auchenorrhyncha: Cicadomorpha", ["Cicadoidea", "Cercopoidea", "Membracoidea"]),
            ("Coleorrhyncha", ["Peloridioidea"]),
            ("Heteroptera: Enicocephalomorpha", ["Enicocephaloidea"]),
            ("Heteroptera: Dipsocoromorpha", ["Dipsocoroidea"]),
            ("Heteroptera: Gerromorpha", ["Mesovelioidea", "Hebroidea", "Hydrometroidea",
                                          "Gerroidea"]),
            ("Heteroptera: Nepomorpha", ["Nepoidea", "Corixoidea", "Ochteroidea",
                                         "Aphelocheiroidea", "Naucoroidea", "Notonectoidea"]),
            ("Heteroptera: Leptopodomorpha", ["Saldoidea", "Leptopodoidea"]),
            ("Heteroptera: Cimicomorpha", ["Reduvioidea", "Thaumastocoroidea", "Tingoidea",
                                           "Miroidea", "Velocipedoidea", "Nabidoidea",
                                           "Naboidea", "Microphysoidea", "Cimicoidea"]),
            ("Heteroptera: Pentatomomorpha", ["Aradoidea", "Idiostoloidea", "Coreoidea",
                                              "Lygaeoidea", "Pyrrhocoroidea", "Pentatomoidea"]),
        ],
        "families": {f: "Coccoidea" for f in (
            "Asterolecaniidae", "Coccidae", "Diaspididae", "Monophlebidae", "Pseudococcidae",
            "Tachardiidae", "Kerriidae", "Margarodidae", "Ortheziidae", "Eriococcidae",
            "Kermesidae", "Lecanodiaspididae", "Cerococcidae", "Dactylopiidae", "Rhizoecidae",
            "Putoidae", "Conchaspididae", "Halimococcidae", "Beesoniidae", "Phoenicococcidae")},
        "sentence": "Superfamilies follow Forero (2008) for the Sternorrhyncha and "
                    "Auchenorrhyncha and Schuh & Weirauch (2020) for the Heteroptera, with the "
                    "portal's split of the Fulgoroidea (Delphacoidea, Meenoploidea).",
        "references": [
            ("Forero 2008", "Forero, D. 2008. The systematics of the Hemiptera. Revista "
             "Colombiana de Entomología 34(1): 1–21."),
            ("Schuh & Weirauch 2020", "Schuh, R.T. & Weirauch, C. 2020. True Bugs of the World "
             "(Hemiptera: Heteroptera): Classification and Natural History. 2nd edition. Siri "
             "Scientific Press, Manchester.")],
        "generic": {"bug", "true bug", "insect"},
    },
}
SPECIES = ("Species", "Subspecies")


def out_dir() -> Path:
    """checklists/ beside private.nosync: iCloud backs it up; .gitignore keeps it out of git."""
    return config.PRIVATE_DIR.parent / "checklists"


# --- citations ------------------------------------------------------------------------------

_INITIALS = re.compile(r"^(?:[A-Z]\.?\s*-?)+$")


def _people(authors: str) -> list[str]:
    """The surnames in an authors field ("Surname, I.", "I. Surname", "A, B & C"), in order."""
    out = []
    for part in re.split(r"\s*(?:&|\band\b|;)\s*", authors.strip().rstrip(".")):
        bits = [b.strip() for b in part.split(",") if b.strip()]
        i = 0
        while i < len(bits):
            b = bits[i]
            if _INITIALS.match(b):          # initials after a surname already taken
                i += 1
                continue
            words = b.split()
            if len(words) > 1 and _INITIALS.match(" ".join(words[:-1]).replace(" ", "")):
                out.append(words[-1])       # "C.F. Brodel"
            elif len(words) > 1 and all(w[:1].isupper() for w in words) and "," not in part \
                    and not any(_INITIALS.match(w) for w in words[1:]):
                out.append(words[-1])       # "Donald Nafus"
            else:
                out.append(re.sub(r"\s+(?:[A-Z]\.?)+$", "", b))
            i += 1
    return [p for p in out if p]


def short_author(doc: dict) -> str:
    people = _people(doc.get("authors") or "")
    if not people:
        return (doc.get("container") or doc.get("title") or doc["doc_id"]).split(":")[0][:40]
    if len(people) == 1:
        return people[0]
    if len(people) == 2:
        return f"{people[0]} & {people[1]}"
    return f"{people[0]} et al."


def short_citations(docs: list[dict]) -> dict[str, str]:
    """doc_id -> "Author Year", with a, b... where two documents would read the same."""
    base = {d["doc_id"]: f"{short_author(d)} {d.get('year') or 'n.d.'}" for d in docs}
    by_label = defaultdict(list)
    for d in sorted(docs, key=lambda d: (d.get("title") or "", d["doc_id"])):
        by_label[base[d["doc_id"]]].append(d["doc_id"])
    out = {}
    for label, ids in by_label.items():
        for n, i in enumerate(ids):
            out[i] = label + ("abcdefghijklmnopqrstuvwxyz"[n] if len(ids) > 1 else "")
    return out


# --- the data -------------------------------------------------------------------------------

@dataclass
class Entry:
    id: str
    name: str
    authorship: str
    rank: str
    common: str = ""
    nativity: str = ""
    guam: bool = False
    islands: list[str] = field(default_factory=list)       # in the Marianas, south to north
    elsewhere: list[str] = field(default_factory=list)     # Palau, FSM, Marshalls
    lit: bool = False                 # a document records it from the Marianas
    specimens: int = 0                # GBIF preserved specimens, Marianas
    observations: int = 0             # GBIF and iNaturalist observations, Marianas
    tag: bool = False                 # an editor's 'present' tag with no document
    old_names: dict[str, list[str]] = field(default_factory=dict)   # printed name -> doc ids
    docs: list[str] = field(default_factory=list)                   # every document treating it
    subspecies: list["Entry"] = field(default_factory=list)

    @property
    def in_marianas(self) -> bool:
        return bool(self.lit or self.specimens or self.observations or self.tag or self.islands)


@dataclass
class Family:
    name: str
    superfamily: str
    species: list[Entry]
    genus_only: list[Entry]

    @property
    def n_guam(self) -> int:
        return sum(1 for e in self.species if e.guam or any(s.guam for s in e.subspecies))


def _plain(name: str) -> str:
    n = re.sub(r"\([^)]*\)", " ", name or "")
    n = re.sub(r"[^A-Za-z\- ]", " ", n)
    return " ".join(n.lower().split())


class Checklist:
    def __init__(self, ds, group: str = "Coleoptera", family: str | None = None):
        self.ds = ds
        self.rows = {r["id"]: r for r in ds["taxa"]}
        self.kids: dict[str, list[dict]] = defaultdict(list)
        for r in ds["taxa"]:
            if r["status"] != "synonym" and r["hidden"] != "yes":
                self.kids[r["parent_id"]].append(r)
        roots = [r for r in ds["taxa"] if r["name"] == group and r["status"] != "synonym"
                 and r["hidden"] != "yes"]
        if not roots:
            raise ValueError(f"no taxon named {group!r}")
        self.group = roots[0]
        self.cls = CLASSIFICATIONS.get(group, {"order": [], "families": {}, "sentence": "",
                                               "references": [], "generic": set()})
        self.higher = {sf: h for h, sfs in self.cls["order"] for sf in sfs}
        self.docs = {d["doc_id"]: d for d in ds["documents"]}
        self._evidence()
        self.families = self._families(family)
        cited = sorted({d for f in self.families for e in self._all(f) for d in e.docs})
        self.cite = short_citations([self.docs[d] for d in cited])

    def _all(self, f: Family):
        for e in f.species:
            yield e
            yield from e.subspecies
        yield from f.genus_only

    def accepted(self, tid: str) -> str | None:
        seen = set()
        r = self.rows.get(tid)
        while r is not None and r["accepted_id"] and r["id"] not in seen:
            seen.add(r["id"])
            r = self.rows.get(r["accepted_id"])
        return r["id"] if r else None

    def _evidence(self):
        """Per accepted taxon: what each kind of source says per area, its islands, the names
        documents printed it under and the documents that treat it. Mentions in passing count
        as citations but not as records (as on the site)."""
        def split(s):
            return [x.strip() for x in (s or "").split("|") if x.strip()]
        self.lit_areas = defaultdict(set)
        self.spec = defaultdict(lambda: defaultdict(int))
        self.obs = defaultdict(lambda: defaultdict(int))
        self.tagged = defaultdict(set)
        self.isles = defaultdict(set)
        self.printed = defaultdict(lambda: defaultdict(set))
        self.cited = defaultdict(set)
        gbif = defaultdict(lambda: defaultdict(int))
        inat = defaultdict(lambda: defaultdict(int))
        for r in self.ds["records"]:
            tid = self.accepted(r["taxon_id"])
            n = int(r["records"] or 0)
            if tid is None or not n:
                continue
            if r["source"] == "gbif_specimens":
                self.spec[tid][r["area"]] += n
            elif r["source"] == "gbif":
                gbif[tid][r["area"]] += n
            elif r["source"] == "inat":
                inat[tid][r["area"]] += n
        for tid in set(gbif) | set(inat):
            for a in set(gbif[tid]) | set(inat[tid]):
                # GBIF's count includes the specimens and iNaturalist's research-grade records
                n = max(gbif[tid][a] - self.spec[tid][a], inat[tid][a])
                if n > 0:
                    self.obs[tid][a] = n
        for r in self.ds["literature"]:
            tid = self.accepted(r["taxon_id"])
            doc_id = r["doc_id"]
            if tid is None or doc_id not in self.docs:
                continue
            self.cited[tid].add(doc_id)
            if r["kind"] != "mention":
                for a in split(r["areas"]):
                    self.lit_areas[tid].add(a)
            names = [x.strip() for x in (r["name_printed"] or "").split(";") if x.strip()]
            if not names and r["taxon_id"] != tid:
                names = [self.rows[r["taxon_id"]]["name"]]
            for printed in names:        # a row may hold two: "Liburnia ochrias; Liburnia eupompe"
                if len(printed.split()) >= 2 \
                        and _plain(printed) != _plain(self.rows[tid]["name"]) \
                        and (self.docs[doc_id].get("region") == "yes" or split(r["areas"])):
                    printed = re.sub(r"[\s.,;:]+$", "", " ".join(printed.split()))
                    self.printed[tid][printed].add(doc_id)
        for r in self.ds["distribution"]:
            tid = self.accepted(r["taxon_id"])
            area = geo.place_area(r["place"])
            if tid is None or area is None or (r["status"] or "present") != "present":
                continue
            doc_id = r["doc_id"]
            if doc_id and doc_id in self.docs:
                self.lit_areas[tid].add(area)
                self.cited[tid].add(doc_id)
            else:
                self.tagged[tid].add(area)
            if r["place"] not in geo.GROUPS:
                self.isles[tid].add(r["place"])
        for r in self.ds["islands"]:
            tid = self.accepted(r["taxon_id"])
            if tid is not None:
                self.isles[tid].add(r["island"])
                doc_id = r["doc_id"]
                if doc_id in self.docs:
                    self.cited[tid].add(doc_id)

    def areas(self, tid: str) -> set[str]:
        out = set(self.lit_areas[tid]) | set(self.spec[tid]) | set(self.obs[tid]) | self.tagged[tid]
        out |= {a for a, d in geo.ISLAND_COORDS.items() if self.isles[tid] & set(d)}
        return out

    def entry(self, r: dict) -> Entry:
        tid = r["id"]
        areas = self.areas(tid)
        isles = [i for i in ISLAND_ORDER if i in self.isles[tid]]
        if "GU" in areas and "Guam" not in isles:
            isles.insert(0, "Guam")
        if "MP" in areas and not any(geo.ISLAND_COORDS["MP"].get(i) for i in isles):
            isles.append("CNMI")
        mar = set(MARIANAS)
        return Entry(
            id=tid, name=r["name"], authorship=r["authorship"], rank=r["rank"],
            common=r["common_name"], nativity=r["nativity"] if r["nativity"] != "unknown" else "",
            guam="GU" in areas,
            islands=isles if areas & mar else [],
            elsewhere=[v for k, v in OTHER_AREAS.items() if k in areas],
            lit=bool(self.lit_areas[tid] & mar),
            specimens=sum(n for a, n in self.spec[tid].items() if a in mar),
            observations=sum(n for a, n in self.obs[tid].items() if a in mar),
            tag=bool(self.tagged[tid] & mar),
            old_names={k: sorted(v) for k, v in sorted(self.printed[tid].items())},
            docs=sorted(self.cited[tid]))

    def walk(self, tid: str):
        for k in self.kids.get(tid, []):
            yield k
            yield from self.walk(k["id"])

    def _families(self, only: str | None) -> list[Family]:
        fams = [r for r in self.walk(self.group["id"]) if r["rank"] == "Family"
                and (only is None or r["name"] == only)]
        if only and not fams:
            raise ValueError(f"no family {only!r} under {self.group['name']}")
        out = []
        for fr in fams:
            species, genus_only = [], []
            below = list(self.walk(fr["id"]))
            for r in below:
                if r["rank"] != "Species":
                    continue
                e = self.entry(r)
                e.subspecies = [s for s in (self.entry(k) for k in self.kids.get(r["id"], [])
                                            if k["rank"] == "Subspecies") if s.in_marianas]
                if e.in_marianas or e.subspecies:
                    species.append(e)
            named = {e.name.split()[0] for e in species}
            for r in below:
                if r["rank"] == "Genus" and r["name"] not in named:
                    e = self.entry(r)
                    if e.in_marianas and not any(
                            self.entry(k).in_marianas for k in self.walk(r["id"])
                            if k["rank"] in SPECIES):
                        genus_only.append(e)
            if not species and not genus_only:
                continue
            sf = fr["superfamily"] or self.cls["families"].get(fr["name"], "")
            out.append(Family(fr["name"], sf, sorted(species, key=lambda e: e.name),
                              sorted(genus_only, key=lambda e: e.name)))
        rank = {s: i for i, s in enumerate(sf for _, sfs in self.cls["order"] for sf in sfs)}
        out.sort(key=lambda f: (rank.get(f.superfamily, len(rank)), f.superfamily, f.name))
        merged: dict[str, Family] = {}
        for f in out:                     # the same family twice (a homonym row): one section
            if f.name in merged:
                merged[f.name].species = sorted(merged[f.name].species + f.species,
                                                key=lambda e: e.name)
                merged[f.name].genus_only += f.genus_only
            else:
                merged[f.name] = f
        return list(merged.values())


# --- the Word document ----------------------------------------------------------------------

def build(ds, group: str = "Coleoptera", family: str | None = None, pdf: bool = False,
          target: Path | None = None) -> Path:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
    from docx.shared import Inches, Pt, RGBColor

    from .keys.word import FONT, _field, _font, to_pdf, _width

    cl = Checklist(ds, group, family)
    grey, blue, dark = RGBColor(0x5A, 0x5A, 0x5A), RGBColor(0x1F, 0x3A, 0x5F), RGBColor(0x22, 0x22, 0x22)
    width = 7.0                              # Letter with 0.75-inch margins
    gutter = 0.2
    group_common = cl.group["common_name"] or group
    what = family or f"{group_common} ({group})"
    title = f"{what} of the Mariana Islands"
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = FONT
    st.font.size = Pt(9.5)
    st.paragraph_format.space_after = Pt(0)
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    for side in ("left_margin", "right_margin"):
        setattr(sec, side, Inches(0.75))
    sec.top_margin, sec.bottom_margin = Inches(0.7), Inches(0.7)
    _font(sec.header.paragraphs[0].add_run(f"{title}: a checklist"), 8, italic=True, color=grey)
    foot = sec.footer.paragraphs[0]
    foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _field(foot, "PAGE")

    def para(size=9.5, before=0, after=0, indent=0.0, hang=0.0, keep=False):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_before, pf.space_after = Pt(before), Pt(after)
        pf.left_indent = Inches(indent)
        pf.first_line_indent = Inches(-hang) if hang else None
        pf.keep_with_next = keep
        return p

    # title page matter
    p = para(before=0, after=2)
    _font(p.add_run(title), 18, bold=True, color=blue)
    p = para(after=8)
    _font(p.add_run(f"A checklist from the Insects of Guam portal, {datetime.date.today():%-d %B %Y}"),
          10, italic=True, color=grey)
    n_sp = sum(len(f.species) for f in cl.families)
    n_gu = sum(f.n_guam for f in cl.families)
    lines = [
        f"{n_sp} species in {len(cl.families)} famil{'y' if len(cl.families) == 1 else 'ies'} "
        f"recorded from the Mariana Islands, {n_gu} of them from Guam.",
        "Names and classification are the portal's (the Catalogue of Life, with names it lacks "
        "added). " + cl.cls["sentence"] + " Families, genera and species are alphabetical.",
        "A species is listed when any source puts it in the Marianas: a document in the portal's "
        "literature library, a museum specimen or an observation (GBIF, iNaturalist), or an "
        "editor's record. The kinds of evidence are shown, so that a species known only from a "
        "photograph can be told from one in the literature.",
    ]
    for t in lines:
        p = para(after=4)
        _font(p.add_run(t), 9.5)
    p = para(before=6, after=3)
    _font(p.add_run("How to read an entry"), 9.5, bold=True, color=blue)
    legend = [
        (GUAM_MARK, "in the margin: recorded from Guam."),
        ("First line:", "the portal's name and author; at the right, the islands of the Marianas "
         "it is recorded from (south to north; CNMI where no island is given) and, in grey, the "
         "rest of Micronesia."),
        ("Second line:", "common name; native or introduced (the portal's status for Micronesia, "
         "where known); evidence from the Marianas (lit. = a document, spec. = museum specimens, "
         "obs. = observations, tag = an editor's record), with counts of GBIF and iNaturalist "
         "records; “as …” = a name used for it in the Guam and Micronesia literature, with who "
         "used it; then every document in the library that treats the species, oldest first. "
         "Full references are at the end."),
    ]
    for head, t in legend:
        p = para(after=2, indent=0.25, hang=0.25)
        _font(p.add_run(head + " "), 9, bold=True, color=blue if head == GUAM_MARK else dark)
        _font(p.add_run(t), 9)

    def cite_list(ids: list[str]) -> str:
        docs = sorted(ids, key=lambda d: (cl.docs[d].get("year") or "9999", cl.cite[d]))
        return "; ".join(cl.cite[d] for d in docs)

    def islands_text(e: Entry) -> tuple[str, str]:
        mar = ", ".join(ISLAND_SHORT.get(i, i) for i in e.islands)
        rest = ", ".join(e.elsewhere)
        return mar, (" · " + rest if mar and rest else rest)

    def entry(e: Entry, sub: bool = False):
        indent = gutter + (0.2 if sub else 0)
        name_size = 9.5 if not sub else 9
        mar, rest = islands_text(e)
        shown = e.name if not sub else "ssp. " + e.name.split()[-1]
        left = _width(shown, name_size) + _width(" " + e.authorship, name_size) * 0.85
        right = _width(mar + rest, 8.5) * 0.85
        p = para(size=name_size, before=3, indent=indent, hang=gutter, keep=True)
        p.paragraph_format.tab_stops.add_tab_stop(Inches(indent))
        p.paragraph_format.tab_stops.add_tab_stop(Inches(width), WD_TAB_ALIGNMENT.RIGHT)
        _font(p.add_run(GUAM_MARK if e.guam else ""), 9, color=blue)
        p.add_run("\t")
        if sub:
            _font(p.add_run("ssp. "), name_size, color=grey)
            _font(p.add_run(e.name.split()[-1]), name_size, italic=True, bold=True)
        else:
            _font(p.add_run(e.name), name_size, italic=True, bold=True)
        if e.authorship:
            _font(p.add_run(" " + e.authorship), name_size, color=dark)
        if mar or rest:
            gap = width - indent - left - right
            if gap < 0.3:                      # no room: the islands open the second line
                p.add_run().add_break()
            p.add_run("\t")
            _font(p.add_run(mar), 8.5, color=dark)
            _font(p.add_run(rest), 8.5, color=grey)
        q = para(size=8, indent=indent)
        bits = []
        if e.common and _plain(e.common).rstrip("s") not in generic:
            bits.append(("", e.common[0].upper() + e.common[1:], False))
        if e.nativity:
            bits.append(("", e.nativity.capitalize(), False))
        ev = [x for x, ok in (("lit.", e.lit), (f"{e.specimens} spec.", e.specimens),
                               (f"{e.observations} obs.", e.observations),
                               ("tag", e.tag and not (e.lit or e.specimens or e.observations)))
              if ok]
        if ev:
            bits.append(("", ", ".join(ev), False))
        first = True
        for _, text, _ in bits:
            _font(q.add_run(("" if first else " · ") + text), 8, color=grey)
            first = False
        for old, ids in e.old_names.items():
            _font(q.add_run(("" if first else " · ") + "as "), 8, color=grey)
            _font(q.add_run(old), 8, italic=True, color=dark)
            _font(q.add_run(f" ({cite_list(ids)})"), 8, color=grey)
            first = False
        if e.docs:
            _font(q.add_run(("" if first else " · ") + cite_list(e.docs)), 8, color=dark)
        for s in e.subspecies:
            entry(s, sub=True)

    last_sf = None
    generic = set(cl.cls["generic"])
    for f in cl.families:
        fam_row = next((r for r in ds["taxa"] if r["name"] == f.name and r["rank"] == "Family"), {})
        generic = set(cl.cls["generic"]) | {_plain(fam_row.get("common_name", "")).rstrip("s")}
        if f.superfamily != last_sf:
            p = para(before=14, after=2, keep=True)
            sf = f.superfamily or "Superfamily not given"
            _font(p.add_run(sf.upper()), 11, bold=True, color=blue)
            if cl.higher.get(f.superfamily):
                _font(p.add_run(f"   {cl.higher[f.superfamily]}"), 9, italic=True, color=grey)
            _rule(p)
            last_sf = f.superfamily
        p = para(before=8, after=1, keep=True)
        _font(p.add_run(f.name), 11, bold=True)
        n = len(f.species)
        _font(p.add_run(f"   {n} species, {f.n_guam} on Guam" if n else "   recorded to genus only"),
              8.5, color=grey)
        for e in f.species:
            entry(e)
        if f.genus_only:
            p = para(size=8, before=4, indent=gutter)
            _font(p.add_run("Recorded to genus only: "), 8, italic=True, color=grey)
            for i, e in enumerate(f.genus_only):
                mar, rest = islands_text(e)
                ev = ", ".join(x for x, ok in (("lit.", e.lit), (f"{e.specimens} spec.", e.specimens),
                                               (f"{e.observations} obs.", e.observations)) if ok)
                _font(p.add_run(("; " if i else "") + e.name), 8, italic=True, color=dark)
                _font(p.add_run(" sp. (" + ", ".join(x for x in (mar + rest, ev) if x) + ")"),
                      8, color=grey)

    # references
    p = para(before=16, after=4, keep=True)
    _font(p.add_run("REFERENCES"), 11, bold=True, color=blue)
    _rule(p)
    for short, full in cl.cls["references"]:
        p = para(size=8, after=2, indent=0.3, hang=0.3)
        _font(p.add_run(short + ". "), 8, bold=True)
        _font(p.add_run(full), 8)
    for d in sorted(cl.cite, key=lambda d: cl.cite[d].lower()):
        doc_row = cl.docs[d]
        p = para(size=8, after=2, indent=0.3, hang=0.3)
        _font(p.add_run(cl.cite[d] + ". "), 8, bold=True)
        _font(p.add_run(doc_row.get("citation") or doc_row.get("title") or d), 8)
        if doc_row.get("url"):
            _font(p.add_run(" " + doc_row["url"]), 7.5, color=grey)

    target = target or out_dir() / f"{title} - checklist.docx"
    target.parent.mkdir(parents=True, exist_ok=True)
    doc.save(target)
    if pdf:
        to_pdf(target)
    return target


def _rule(p):
    """A thin rule under a heading paragraph."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    ppr = p._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    b = OxmlElement("w:bottom")
    for k, v in (("w:val", "single"), ("w:sz", "4"), ("w:space", "1"), ("w:color", "8FA3B8")):
        b.set(qn(k), v)
    bdr.append(b)
    ppr.append(bdr)
