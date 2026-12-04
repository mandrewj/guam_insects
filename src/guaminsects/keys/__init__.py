"""Identification keys from the literature as a printable Word document (`guaminsects key ...`),
driven by the /make-key skill. Everything it reads or writes stays in keys/:
the papers are in copyright, so a translated key with the original drawings is for private
study only (CLAUDE.md rule 4): never committed, published on the site or sent anywhere.

find     the pages of a document that hold keys (couplet lines, "key to" / "Bestimmungstabelle"
         headings), its printed page numbers and any gaps in them (pages missing from the scan)
pages    the text of some pages (extracting it first if this machine has not)
figures  every figure on the scanned pages, cropped whole and split into its lettered panels,
         with the caption the scan's text layer has -> keys/<doc_id>/figures/
         and figures.json; a <figure>-check.png per figure shows the panels and the letters given
check    a key file (below) against itself and the dataset: couplet structure, taxon ids,
         figure ids, and the portal's taxa under each key's group that the key does not reach
build    a key file -> keys/<name>.docx (and a PDF preview with --pdf); keys/ holds the finished
         documents together, keys/<doc_id>/ the working files

A key file is JSON, written by Claude after reading the keys (translated, OCR errors fixed):

    {"doc_id": "iom-17-3-tenebrionidae",
     "title": "Keys to the Tenebrionidae of Micronesia",
     "language": "German", "translated_by": "claude-opus-5-5",
     "notes": ["document-wide issues, e.g. pages missing from the scan"],
     "figures": {"2a": {"file": "p017-fig02a.png", "caption": "Bradymerus kondoi: head and pronotum",
                        "taxon": "ABCDE", "page": "201", "pdf_page": 17}},
     "keys": [{"title": "Key to the genera of Bolitophagini", "group": "<taxon id>",
               "rank": "genus", "pages": "201", "pdf_pages": "17",
               "issues": "one short sentence: species not included, errors, problems",
               "couplets": [
                 {"n": 1, "leads": [{"text": "Antennae 11-segmented", "to": 2},
                                    {"text": "Antennae 10-segmented", "taxon": "ABCDE",
                                     "as": "Bradymerus kondoi", "figs": ["2a"]}]},
                 {"n": 2, "from": 1, "leads": [{"text": "...", "name": "Uloma sp."},
                                               {"text": "...", "key": 3}]}]}]}

A lead ends in "to" (the next couplet) or in any of: "tribe" (a rank the portal does not keep,
shown in bold), "taxon" (a portal id; the document shows its current name, with the printed
name "as" under it when they differ) or "name" (a taxon the portal lacks, shown as printed),
and "key" (the number of another key in the file, 1-based), e.g. a tribe and its genus key.

Optional: on the file, "file" (the .docx name), "short_source" (the source line of each key),
"source" (the citation, else the document's), "group" + "ranks" (the portal's taxa of those
ranks under the group that no key reaches); on a key, "group" + "rank" (the same for one key),
"intro" (the original's remarks before the couplets), "missing" (couplet numbers on pages lost
from the scan: leads may go to them), "figs" (figures for the plate that no lead cites),
"new_page", "doc_id" and "short_source" (a key taken from another document, for one
document per group from several papers); on a couplet, "incomplete" (the original gives fewer than two leads) with
"incomplete_note"; on a figure, "doc_id" (its paper, when not the file's), "label" (shown in place of its id), "taxon" or "name", "as", "guam" (a name the portal lacks, known
from Guam), "crop" ([x0, y0, x1, y1], fractions of the image: drawings the finder left joined).
On a lead, "guam": true marks a name the portal lacks as known from Guam (from the paper).
"""
