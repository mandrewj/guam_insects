---
name: make-key
description: Turn the identification keys in one paper of the literature library into a single printable Word document - translated into English where needed, names as the Insects of Guam portal has them (the printed name noted), the paper's drawings cropped into a plate after each key, and a short note of each key's problems. Private study only; output stays in keys/. Data machine only (needs the PDFs and poppler). Use when the user says /make-key <doc_id> or asks for a key document for a group.
---

# /make-key `<doc_id>`

You read and translate; `uv run guaminsects key ...` does everything deterministic. The template
run is IOM 17-3 (Kulzer 1957, Tenebrionidae, German):
`keys/iom-17-3-tenebrionidae/key.json`. Read it before writing a new key file. Other finished examples, one per kind of problem:
Carabidae (IOM 15-1, lead-numbered couplets), Curculionidae (`plazi-d0309e8b`: two papers in one
document, `doc_id` on keys and figures), Cerambycidae (IOM 17-2, many old combinations),
Elateridae (IOM 16-1, lost pages, a three-lead couplet), Coccinellidae (IOM 16-5, keys set inline
in the text, dissection plates only).

## Rules that never bend

- **The papers are in copyright** (CLAUDE.md rule 4). The translated keys and the cropped drawings
  are for the user's private study: everything stays in `keys/` (finished documents) and `keys/<doc_id>/` (working files). Never
  commit it, put it in `dataset/` or the site, upload it, or paste it anywhere (including an
  Artifact). Nothing from this skill changes `dataset/`.
- Names are the portal's. Never edit `dataset/` to make a key fit. A duplicate, a misplaced
  name or a missing taxon you notice is reported to the user (and in the document's notes), not
  fixed.

## Steps

1. **Find the keys.** `uv run guaminsects key find <doc_id>` lists the pages with keys (headings
   such as "Key to", "Bestimmungstabelle", couplet lines with dot leaders), the printed page of
   each PDF page, and **MISSING** printed pages (scans often lose some). Also check every genus
   section for a species key the finder missed.
2. **Read them.** `uv run guaminsects key pages <doc_id> --pages a-b`. The OCR text loses
   leads, merges columns and garbles names. Where a couplet looks wrong (one lead, numbers that
   do not chain), look at the page image (`keys/<doc_id>/figures/pages.nosync/pNNN.png`,
   rendered by step 3; crop it with PIL and read the crop) before calling it an error of the
   original. Not every key has a heading: grep the text for "following key", "separated as
   follows" and "may be separated" too. `key pages` without `--pages` prints only the first
   pages: give the whole range.
3. **Crop the figures.** `uv run guaminsects key figures <doc_id>` writes every figure, whole and
   per panel, with `figures.json` and a `*-check.png` overlay. Look at the overlays (a contact
   sheet is quickest): the panel letters are a guess in reading order. Match them to the
   captions, and drop false figures (tables, ornaments). Scans without a text layer are read
   with Tesseract. Tissue guards and show-through make blank pages: plates may be on alternate
   pages. Where the panels are detected wrongly, use the whole figure with `crop`
   [x0, y0, x1, y1] (fractions) per panel. A plate with figures of several taxa can be shown
   whole once (`label` "1–10", the caption naming each).
4. **Match the names.** For each name in the keys, find the portal's taxon:
   `dataset/taxa.csv` (follow `accepted_id` for synonyms) and the document's rows in
   `dataset/literature.csv` (`name_printed` -> `taxon_id`). Use the id even when it is a
   synonym; the build shows the current name with "as <printed name>" under it. A taxon the portal
   lacks is a `name` (shown as printed). A rank the portal does not keep (a tribe, a subfamily)
   is a `tribe` before the taxon, or a `name` alone. `keys/portal_names.py
   <family id>` lists the portal's genera and species under a family, synonyms with "= accepted"
   and a G for those recorded from Guam. An old combination the portal lacks (the paper's genus
   since split or moved) is resolved by hand to the current name and given `as` the printed
   name. Check that a synonym's accepted name is really in the family: a wrong match elsewhere
   is a portal problem to report.
5. **Write the key file** `keys/<doc_id>/key.json` (format:
   `src/guaminsects/keys/__init__.py`):
   - one entry per key, in the paper's order, with `pages` (printed) and `pdf_pages`;
   - couplets in the original's numbering, with `from`; each lead **translated** into plain
     English (morphological terms as a coleopterist would write them; OCR errors fixed; sizes,
     localities and subgenus remarks kept);
   - a lead to another key in the file uses `key`; a couplet on a lost page goes in `missing`;
     a couplet the original gives with one lead is `incomplete`; a couplet may have three leads
     where the original does; keys written as numbered leads ("1 (4)") are rewritten as
     couplets, the original numbers kept in the text where the paper cites them;
   - a key from another document joins the file with its own `doc_id` (and `short_source`);
     its figures carry the same `doc_id`, and `label` where the figure ids would clash;
   - `figs` on the leads whose taxon a figure shows; `figures` with a short English caption
     ("habitus", "head and pronotum"), the taxon and the page;
   - `issues` per key, one or two short sentences: the portal's species the key misses
     (step 6 lists them), taxa keyed but not in the portal, lost pages, errors of the original
     (a missing lead, a size that disagrees with the description), name changes worth knowing;
   - `notes` for the whole document: missing pages and figures, groups with no key, taxa in the
     portal the paper does not treat, portal problems found (duplicates, empty genera);
   - `group` (the family) and `ranks: ["genus"]` on the file, and `group` and `rank` on each
     species key.
   Species recorded from Guam get a black circle (●) after the name automatically, from the
   portal's records (GBIF, iNaturalist, literature, editors' tags), genera when any species is;
   a name the portal lacks is marked with `"guam": true` when the paper records it from Guam.
   For a long file, write a short Python builder (in the scratchpad, from the repository root)
   instead of the JSON by hand, with the helpers in `keys/`:
   - `keys/keytext.py <text.txt> -1` lists the key headings in a `key pages` dump with their
     line ranges; `keytext.py <text.txt> a b` prints keys a to b, leaders cleaned;
   - `keys/show.sh <text.txt> START END <family id> [genus]` (wrapping `keys/draft.py`) drafts
     the couplets from those lines: numbers, `from`, endings and names matched to the portal,
     for checking and translating by hand;
   - `keys/kb.py`: `Book(family_id, doc_id)` resolves printed names (`b.t(name)`, `b.sp(epithet)`
     with `b.genus`; `b.alias` maps old combinations to the portal's names), collects figures
     (`b.fig`) and keys (`b.key`), and `b.write(path, ...)` writes the file and lists the names
     the portal lacks; `L(text, end, figs=...)` and `C(n, lead, lead, from)` build leads and
     couplets.
6. **Check.** `uv run guaminsects key check keys/<doc_id>/key.json`. Fix every
   error. Each warning is a taxon the portal has that a key does not reach. Explain it in an
   `issues` note or in `notes`, or make the lead reach it if you mismatched a name.
7. **Build.** `uv run guaminsects key build keys/<doc_id>/key.json --pdf`
   writes the .docx and a PDF preview (LibreOffice, else Microsoft Word through AppleScript).
   Render the PDF (`pdftoppm -r 110 -png`), look at every page, and fix what does not print
   cleanly: names in the margin, a heading alone at a page foot, a plate split badly.
   `keys/preview.sh <key.json> <sheet.png>` does the build (closing open Word
   documents first), prints the page count and writes a contact sheet of all pages; look at the
   sheet, then at single pages where something looks wrong.
8. **Report** to the user: the .docx path, the keys and couplets, the document's problems
   (missing pages, untreated groups), the portal problems found, and what the user might do
   next (for instance /ingest-literature for accounts the portal has not linked). Commit only
   code changes, never the output.
9. **Clean up** once the user is happy with the document: the .docx and its PDF are in `keys/`
   with the other finished keys; delete the working folder `keys/<doc_id>/` (key.json,
   figures, page renders, text dumps). A document found wrong later is redone from the paper.
