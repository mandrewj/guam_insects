---
name: make-key
description: Turn the identification keys in one paper of the literature library into a single printable Word document - translated into English where needed, names as the Insects of Guam portal has them (the printed name noted), the paper's drawings cropped into a plate after each key, and a short note of each key's problems. Private study only; output stays in private.nosync/keys/. Data machine only (needs the PDFs and poppler). Use when the user says /make-key <doc_id> or asks for a key document for a group.
---

# /make-key `<doc_id>`

You read and translate; `uv run guaminsects key ...` does everything deterministic. The template
run is IOM 17-3 (Kulzer 1957, Tenebrionidae, German):
`private.nosync/keys/iom-17-3-tenebrionidae/key.json`. Read it before writing a new key file.

## Rules that never bend

- **The papers are in copyright** (CLAUDE.md rule 4). The translated keys and the cropped drawings
  are for the user's private study: everything stays in `private.nosync/keys/<doc_id>/`. Never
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
   do not chain), look at the page image (`private.nosync/keys/<doc_id>/figures/pages/pNNN.png`,
   rendered by step 3; crop it with PIL and read the crop) before calling it an error of the
   original.
3. **Crop the figures.** `uv run guaminsects key figures <doc_id>` writes every figure, whole and
   per panel, with `figures.json` and a `*-check.png` overlay. Look at the overlays (a contact
   sheet is quickest): the panel letters are a guess in reading order. Match them to the
   captions, and drop false figures (tables, ornaments).
4. **Match the names.** For each name in the keys, find the portal's taxon:
   `dataset/taxa.csv` (follow `accepted_id` for synonyms) and the document's rows in
   `dataset/literature.csv` (`name_printed` -> `taxon_id`). Use the id even when it is a
   synonym; the build shows the current name with "as <printed name>" under it. A taxon the portal
   lacks is a `name` (shown as printed). A rank the portal does not keep (a tribe) is a `tribe`.
5. **Write the key file** `private.nosync/keys/<doc_id>/key.json` (format:
   `src/guaminsects/keys/__init__.py`):
   - one entry per key, in the paper's order, with `pages` (printed) and `pdf_pages`;
   - couplets in the original's numbering, with `from`; each lead **translated** into plain
     English (morphological terms as a coleopterist would write them; OCR errors fixed; sizes,
     localities and subgenus remarks kept);
   - a lead to another key in the file uses `key`; a couplet on a lost page goes in `missing`;
     a couplet the original gives with one lead is `incomplete`;
   - `figs` on the leads whose taxon a figure shows; `figures` with a short English caption
     ("habitus", "head and pronotum"), the taxon and the page;
   - `issues` per key, one or two short sentences: the portal's species the key misses
     (step 6 lists them), taxa keyed but not in the portal, lost pages, errors of the original
     (a missing lead, a size that disagrees with the description), name changes worth knowing;
   - `notes` for the whole document: missing pages and figures, groups with no key, taxa in the
     portal the paper does not treat, portal problems found (duplicates, empty genera);
   - `group` (the family) and `ranks: ["genus"]` on the file, and `group` and `rank` on each
     species key.
6. **Check.** `uv run guaminsects key check private.nosync/keys/<doc_id>/key.json`. Fix every
   error. Each warning is a taxon the portal has that a key does not reach. Explain it in an
   `issues` note or in `notes`, or make the lead reach it if you mismatched a name.
7. **Build.** `uv run guaminsects key build private.nosync/keys/<doc_id>/key.json --pdf`
   writes the .docx and a PDF preview (LibreOffice, else Microsoft Word through AppleScript).
   Render the PDF (`pdftoppm -r 110 -png`), look at every page, and fix what does not print
   cleanly: names in the margin, a heading alone at a page foot, a plate split badly.
8. **Report** to the user: the .docx path, the keys and couplets, the document's problems
   (missing pages, untreated groups), the portal problems found, and what the user might do
   next (for instance /ingest-literature for accounts the portal has not linked). Commit only
   code changes, never the output.
