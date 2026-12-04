"""guaminsects key: the key-file check, the Word document, and the page finder."""

import copy

import pytest
from docx import Document
from PIL import Image

from guaminsects import config, dataset
from guaminsects.keys import pages, spec, word

DOC = "d1"


@pytest.fixture
def ds(world):
    return dataset.load(world)


@pytest.fixture
def private(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PRIVATE_DIR", tmp_path / "private")
    figs = spec.out_dir(DOC) / "figures"
    figs.mkdir(parents=True)
    Image.new("L", (300, 200), 255).save(figs / "p001-fig01.png")
    return figs


KEY = {
    "doc_id": DOC, "title": "Keys to Oryctes", "language": "German", "translated_by": "test",
    "notes": ["Page 3 is missing from the scan."],
    "figures": {"1": {"file": "p001-fig01.png", "taxon": "ORGIG", "caption": "habitus",
                      "page": "12", "pdf_page": 1}},
    "keys": [
        {"title": "Key to the genera", "pages": "11", "pdf_pages": "1",
         "couplets": [{"n": 1, "leads": [
             {"text": "Horn long", "tribe": "Oryctini", "taxon": "ORYCT", "key": 2},
             {"text": "Horn absent", "name": "Callirhipidae"}]}]},
        {"title": "Key to the species of Oryctes", "pages": "12", "pdf_pages": "2",
         "group": "ORYCT", "rank": "species", "issues": "O. marianus is not keyed.",
         "couplets": [
             {"n": 1, "leads": [{"text": "Large", "to": 2},
                                {"text": "Small", "taxon": "gbif:2080570",
                                 "as": "Scarabaeus rhinoceros"}]},
             {"n": 2, "from": 1, "leads": [
                 {"text": "Black, shining", "taxon": "ORGIG", "figs": ["1"]},
                 {"text": "Brown", "name": "Oryctes sp. A"}]}]},
    ],
}


def test_a_good_key_passes_and_reports_what_it_misses(ds, private):
    errors, warns = spec.check(ds, KEY)
    assert errors == []
    assert any("Oryctes marianus gbif:777" in w for w in warns)
    assert not any("Oryctes rhinoceros" in w for w in warns)       # reached through its synonym


def test_structural_errors_are_reported(ds, private):
    bad = copy.deepcopy(KEY)
    c = bad["keys"][1]["couplets"]
    c[0]["leads"][1] = {"text": "Small", "to": 3, "taxon": "ORRHI"}  # two endings
    c[1]["leads"].append({"text": "Loop", "to": 1})                 # back to the first
    c.append({"n": 4, "leads": [{"text": "Alone", "taxon": "NOPE"}]})
    bad["keys"][0]["couplets"][0]["leads"][0]["key"] = 9
    bad["figures"]["1"]["file"] = "missing.png"
    errors, _ = spec.check(ds, bad)
    text = "\n".join(errors)
    for expect in ("ends in", "a loop", "couplet 4 is never reached", "1 lead(s)",
                   "unknown taxon NOPE", "points at key 9", "no file 'missing.png'"):
        assert expect in text, expect


def test_incomplete_couplets_and_lost_pages_are_allowed(ds, private):
    k = copy.deepcopy(KEY)
    k["keys"][1]["missing"] = [5]
    k["keys"][1]["couplets"][1]["leads"] = [{"text": "Brown", "to": 5}]
    k["keys"][1]["couplets"][1]["incomplete"] = True
    errors, _ = spec.check(ds, k)
    assert errors == []


def test_names_follow_the_portal_with_the_printed_name_as_a_note(ds):
    names = spec.Names(ds)
    assert spec.label(names, {"taxon": "gbif:2080570", "as": "Scarabaeus rhinoceros"}) == \
        ("Oryctes rhinoceros", True, "Scarabaeus rhinoceros")
    assert spec.label(names, {"taxon": "ORGIG", "as": "Oryctes gigas"})[2] == ""
    assert spec.label(names, {"name": "Callirhipidae"})[1] is False
    assert names.lineage("ORGIG")[:2] == ["ORGIG", "ORYCT"]


def test_build_writes_a_word_document(ds, private):
    path = word.build(ds, KEY)
    assert path.parent == spec.out_dir(DOC) and path.suffix == ".docx"
    doc = Document(str(path))
    body = "\n".join(p.text for p in doc.paragraphs)
    cells = "\n".join(c.text for t in doc.tables for r in t.rows for c in r.cells)
    assert "Translated from the German" in body
    assert "Page 3 is missing from the scan." in body
    assert f"Oryctini: Oryctes {spec.GUAM_MARK} → Key 2" in body
    assert "Oryctes rhinoceros" in body and "as Scarabaeus rhinoceros" in body
    assert "Issues: O. marianus is not keyed." in body
    assert f"Fig. 1. Oryctes gigas {spec.GUAM_MARK}: habitus" in cells
    assert len(doc.inline_shapes) == 1


def _page(n, head, body="text"):
    return {"page": n, "text": f"{head}\n{body}", "method": "text"}


def test_printed_pages_and_gaps():
    heads = {1: "185", 2: "Insects of Micronesia-Vol. 17, No.3, 1957", 3: "187 Insects",
             4: "Kulzer: Tenebrionidae 188", 5: "21 3", 6: "Kulzer: Tenebrionidae ,214"}
    folios = pages.printed([_page(n, h) for n, h in heads.items()])
    assert folios == {1: 185, 2: 186, 3: 187, 4: 188, 5: 213, 6: 214}
    assert pages.gaps(folios) == [{"pdf_after": 4, "printed_after": 188, "pdf_before": 5,
                                   "printed_before": 213, "missing": 24}]


def test_key_pages_are_found():
    key = "BESTIMMUNGSTABELLE DER ARTEN\n1. Halsschild breit .......... 2\n" \
          "   Halsschild schmal .......... dybasi\n2 (1). Gross .......... gossi"
    found = pages.find([_page(1, "190", key), _page(2, "191", "Prose only, no key here.")])
    assert [f["page"] for f in found] == [1]


def test_taxa_recorded_from_guam_are_marked(ds, private):
    names = spec.Names(ds)
    assert {"ORRHI", "ORGIG", "ORYCT", "CALIS"} <= names.guam      # records, literature, parents
    assert "gbif:777" not in names.guam                             # Palau only
    assert names.on_guam({"taxon": "gbif:2080570"})                 # a synonym of ORRHI
    assert names.on_guam({"name": "Oryctes sp. A", "guam": True})
    body = "\n".join(p.text for p in Document(str(word.build(ds, KEY))).paragraphs)
    assert f"Oryctes gigas {spec.GUAM_MARK}" in body
    assert f"Oryctes sp. A {spec.GUAM_MARK}" not in body
    assert "recorded from Guam" in body
