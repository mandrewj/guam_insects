"""A key file -> a printable Word document: a title page, then one key per section, each with
its source pages and a short note of its problems, the couplets with dot leaders, and a plate
of the figures it cites."""

import datetime
import os
import shutil
import subprocess
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image

from .spec import GUAM_MARK, Names, keys_dir, label, out_dir

FONT = "Georgia"
GREY = RGBColor(0x55, 0x55, 0x55)
BLUE = RGBColor(0x1F, 0x3A, 0x5F)
TEXT_WIDTH = 6.5           # inches: Letter with 1-inch margins
HANG = 0.72                # the couplet number column ("126 (125)." fits)
PLATE_COLS = 3
MAX_H = 2.6                # inches: the tallest a plate image is drawn
FONT_FILE = Path("/System/Library/Fonts/Supplemental/Georgia Bold Italic.ttf")


def _width(text: str, size: float = 10) -> float:
    """Inches the text takes in bold italic Georgia (an estimate where the font is missing)."""
    try:
        from PIL import ImageFont
        return ImageFont.truetype(str(FONT_FILE), int(size * 10)).getlength(text) / 720
    except OSError:
        return len(text) * size * 0.0075


def _target(names: Names, key: dict, lead: dict) -> str:
    """The text a lead ends in at the right margin (without the 'as' note)."""
    if "to" in lead:
        return str(lead["to"]) + (" [page missing]" if lead["to"] in key.get("missing", []) else "")
    parts = [lead["tribe"]] if lead.get("tribe") else []
    if "taxon" in lead or "name" in lead:
        parts = [": ".join(parts + [label(names, lead)[0]])]
        if names.on_guam(lead):
            parts.append(GUAM_MARK)
    if "key" in lead:
        parts.append(f"\u2192 Key {lead['key']}")
    return " ".join(parts)


def _font(run, size=None, italic=None, bold=None, color=None):
    run.font.name = FONT
    if size:
        run.font.size = Pt(size)
    if italic is not None:
        run.italic = italic
    if bold is not None:
        run.bold = bold
    if color is not None:
        run.font.color.rgb = color
    return run


def _field(paragraph, code: str, size=8):
    run = paragraph.add_run()
    for kind, text in (("begin", None), (None, code), ("separate", None), ("end", None)):
        if kind:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), kind)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = text
        run._r.append(el)
    _font(run, size, color=GREY)


def _shade(paragraph, fill="EEF2F6"):
    ppr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    ppr.append(shd)


def _no_split(row):
    trpr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:cantSplit")
    trpr.append(el)


def _setup(doc: Document, title: str):
    st = doc.styles["Normal"]
    st.font.name = FONT
    st.font.size = Pt(10)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    st.paragraph_format.space_after = Pt(0)
    for name, size in (("Title", 20), ("Heading 1", 14), ("Heading 2", 11)):
        h = doc.styles[name]
        h.font.name = FONT
        h.font.size = Pt(size)
        h.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, side, Inches(1))
    head = sec.header.paragraphs[0]
    _font(head.add_run(title), 8, italic=True, color=GREY)
    foot = sec.footer.paragraphs[0]
    foot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _field(foot, "PAGE")


def _mark(p, size=10):
    _font(p.add_run(" " + GUAM_MARK), size, bold=False, color=BLUE)


def _name_runs(p, shown: str, italic: bool, note: str, size=10, bold=True):
    _font(p.add_run(shown), size, italic=italic, bold=bold)
    if note:
        _font(p.add_run(f" (as {note})"), size - 1, italic=False, bold=False, color=GREY)


def _lead(doc, names: Names, key: dict, couplet: dict, lead: dict, first: bool, last: bool,
          labels: dict | None = None):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    # the description wraps short of the room its target needs, so a long name never runs
    # into the margin; a short target ("2") leaves the description the whole line
    pf.right_indent = Inches(min(_width(_target(names, key, lead)) + 0.25, 3.0))
    pf.left_indent = Inches(HANG)
    pf.first_line_indent = Inches(-HANG)
    pf.tab_stops.add_tab_stop(Inches(HANG))
    pf.tab_stops.add_tab_stop(Inches(TEXT_WIDTH), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
    pf.space_after = Pt(5 if last else 1)
    pf.keep_with_next = not last
    pf.widow_control = True
    if first:
        num = f"{couplet['n']}"
        if couplet.get("from") is not None:
            num += f" ({couplet['from']})"
        _font(p.add_run(num + "."), 10, bold=True)
    else:
        _font(p.add_run("–"), 10, bold=True)
    p.add_run("\t")
    _font(p.add_run(lead["text"].strip()), 10)
    if lead.get("figs"):
        _font(p.add_run(" (Fig. " + ", ".join((labels or {}).get(f, f) for f in lead["figs"]) + ")"), 9, color=GREY)
    p.add_run("\t")
    if "to" in lead:
        _font(p.add_run(str(lead["to"])), 10, bold=True)
        if lead["to"] in key.get("missing", []):
            _font(p.add_run(" [page missing]"), 8, italic=True, color=GREY)
        return
    if lead.get("tribe"):
        _font(p.add_run(lead["tribe"]), 10, bold=True)
        if "taxon" in lead or "name" in lead:
            _font(p.add_run(": "), 10, bold=True)
    note = ""
    if "taxon" in lead or "name" in lead:
        shown, italic, note = label(names, lead)
        _name_runs(p, shown, italic, "")
        if names.on_guam(lead):
            _mark(p)
    if "key" in lead:
        _font(p.add_run((" \u2192 " if ("taxon" in lead or "name" in lead or "tribe" in lead) else "")
                        + f"Key {lead['key']}"), 10, bold=True)
    if note:                                   # the original's name, under the target
        pf.space_after = Pt(0)
        pf.keep_with_next = True
        q = doc.add_paragraph()
        q.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        q.paragraph_format.space_after = Pt(5 if last else 1)
        q.paragraph_format.keep_with_next = not last
        _font(q.add_run(f"as {note}"), 8.5, italic=False, color=GREY)


def _source(base: Path, fid: str, f: dict) -> Path:
    """The image a figure entry names, cut to its 'crop' box (fractions of the image: x0, y0,
    x1, y1) when it has one: for drawings the panel finder could not part."""
    img = base / f["file"]
    if not f.get("crop"):
        return img
    out = base / "crops" / f"{fid}.png"
    out.parent.mkdir(exist_ok=True)
    with Image.open(img) as im:
        x0, y0, x1, y1 = f["crop"]
        w, h = im.size
        im.crop((int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h))).save(out)
    return out


def k_source(rows: dict, doc_id: str) -> str:
    return rows.get(doc_id, {}).get("citation") or doc_id


def _plate(doc, names: Names, spec: dict, fig_ids: list[str]):
    figs = spec.get("figures", {})
    if not fig_ids:
        return
    h = doc.add_paragraph()
    h.paragraph_format.space_before = Pt(12)
    h.paragraph_format.space_after = Pt(4)
    h.paragraph_format.keep_with_next = True
    _font(h.add_run("Figures"), 10, bold=True, color=RGBColor(0x1F, 0x3A, 0x5F))
    col_w = TEXT_WIDTH / PLATE_COLS - 0.12
    table = doc.add_table(rows=0, cols=PLATE_COLS)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    row = None
    for i, fid in enumerate(fig_ids):
        if i % PLATE_COLS == 0:
            row = table.add_row()
            _no_split(row)
        f = figs[fid]
        cell = row.cells[i % PLATE_COLS]
        img = _source(out_dir(f.get("doc_id") or spec["doc_id"]) / "figures", fid, f)
        with Image.open(img) as im:
            w, hgt = im.size
        width = min(col_w, MAX_H * w / hgt)          # at most MAX_H inches tall
        pic = cell.paragraphs[0]
        pic.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pic.add_run().add_picture(str(img), width=Inches(width))
        cap = cell.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.paragraph_format.space_after = Pt(8)
        _font(cap.add_run(f"Fig. {f.get('label') or fid}. "), 8, bold=True)
        if f.get("taxon") or f.get("name"):
            ref = {"taxon": f["taxon"], "as": f.get("as", "")} if f.get("taxon") else {"name": f["name"]}
            shown, italic, note = label(names, ref)
            _name_runs(cap, shown, italic, note, size=8, bold=False)
            if names.on_guam({**ref, "guam": f.get("guam")}):
                _mark(cap, 8)
            if f.get("caption"):
                _font(cap.add_run(": " + f["caption"]), 8)
        elif f.get("caption"):
            _font(cap.add_run(f["caption"]), 8)
        where = "p. " + str(f["page"]) if f.get("page") else ""
        if f.get("pdf_page"):
            where += (", " if where else "") + f"PDF p. {f['pdf_page']}"
        if where:
            _font(cap.add_run(f" ({where})"), 7, color=GREY)


def _tail(doc):
    """Word needs a paragraph after a closing table: make it 1 pt, so that a plate filling its
    page does not leave a blank page behind it."""
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = pf.space_after = Pt(0)
    pf.line_spacing = Pt(1)
    rpr = OxmlElement("w:rPr")
    for tag in ("w:sz", "w:szCs"):
        el = OxmlElement(tag)
        el.set(qn("w:val"), "2")
        rpr.append(el)
    p._p.get_or_add_pPr().append(rpr)


def build(ds, spec: dict, target: Path | None = None, pdf: bool = False) -> Path:
    names = Names(ds)
    rows = {d["doc_id"]: d for d in ds["documents"]}
    labels = {k: f.get("label") or k for k, f in spec.get("figures", {}).items()}
    citation = spec.get("source") or rows.get(spec["doc_id"], {}).get("citation", spec["doc_id"])
    others = []                     # keys taken from other documents (see keys/__init__.py)
    for k in spec["keys"]:
        d = k.get("doc_id")
        if d and d != spec["doc_id"] and d not in others:
            others.append(d)
    citations = [citation] + [k_source(rows, d) for d in others]
    doc = Document()
    _setup(doc, spec["title"])

    t = doc.add_paragraph(style="Title")
    t.add_run(spec["title"])
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(10)
    lang = spec.get("language")
    _font(p.add_run(("Translated from the " + lang + " and adapted from " if lang
                     else "Adapted from ") + "; and ".join(citations)), 10, italic=True)
    for line in (
        "Names are those of the Insects of Guam portal (" + datetime.date.today().isoformat()
        + "); where the original used another name it follows in grey as “as …”.",
        "Couplet numbers are the original’s, with the couplet that leads to each in "
        "brackets. Figures are cropped from the original and gathered after each key.",
        "Page references give the printed page and, in brackets, the page of the PDF.",
        GUAM_MARK + " after a name: recorded from Guam (in the portal's GBIF, iNaturalist, "
        "literature or editors' records; for a genus or tribe, at least one of its species).",
    ):
        q = doc.add_paragraph()
        q.paragraph_format.space_after = Pt(4)
        _font(q.add_run(line), 9.5)
    if spec.get("notes"):
        q = doc.add_paragraph()
        q.paragraph_format.space_before = Pt(8)
        _font(q.add_run("Problems with the source"), 10, bold=True)
        for n in spec["notes"]:
            q = doc.add_paragraph(style="List Bullet")
            _font(q.add_run(n), 9.5)
    q = doc.add_paragraph()
    q.paragraph_format.space_before = Pt(10)
    _font(q.add_run("Keys"), 10, bold=True)
    for ki, key in enumerate(spec["keys"], 1):
        q = doc.add_paragraph()
        q.paragraph_format.left_indent = Inches(0.25)
        q.paragraph_format.tab_stops.add_tab_stop(Inches(TEXT_WIDTH), WD_TAB_ALIGNMENT.RIGHT,
                                                  WD_TAB_LEADER.DOTS)
        _font(q.add_run(f"{ki}. {key['title']}"), 9.5)
        q.add_run("\t")
        _font(q.add_run("p. " + str(key.get("pages", ""))), 9.5)
    q = doc.add_paragraph()
    q.paragraph_format.space_before = Pt(18)
    _font(q.add_run(f"For private study only: the original is in copyright. "
                    f"Translation and layout: {spec.get('translated_by', '')}."), 8,
          italic=True, color=GREY)

    for ki, key in enumerate(spec["keys"], 1):
        h = doc.add_paragraph(style="Heading 1")
        h.paragraph_format.page_break_before = ki == 1 or bool(key.get("new_page"))
        h.paragraph_format.space_before = Pt(0 if h.paragraph_format.page_break_before else 26)
        h.paragraph_format.keep_with_next = True
        h.add_run(f"{ki}. {key['title']}")
        src = doc.add_paragraph()
        src.paragraph_format.keep_with_next = True
        where = f"p. {key['pages']}" if key.get("pages") else ""
        if key.get("pdf_pages"):
            where += f" (PDF p. {key['pdf_pages']})"
        if key.get("doc_id") and key["doc_id"] != spec["doc_id"]:
            short = key.get("short_source") or k_source(rows, key["doc_id"])
        else:
            short = key.get("short_source") or spec.get("short_source", citation)
        _font(src.add_run(f"Source: {short}, {where}"), 8.5,
              color=GREY)
        if key.get("issues"):
            iss = doc.add_paragraph()
            iss.paragraph_format.space_before = Pt(4)
            iss.paragraph_format.space_after = Pt(8)
            iss.paragraph_format.keep_with_next = True
            _shade(iss)
            _font(iss.add_run("Issues: "), 8.5, bold=True)
            _font(iss.add_run(key["issues"]), 8.5)
        else:
            src.paragraph_format.space_after = Pt(8)
        if key.get("intro"):
            q = doc.add_paragraph()
            q.paragraph_format.space_after = Pt(6)
            q.paragraph_format.keep_with_next = True
            _font(q.add_run(key["intro"]), 9.5, italic=True)
        cited = []
        for c in key["couplets"]:
            leads = c["leads"]
            for li, lead in enumerate(leads):
                last = li == len(leads) - 1 and not c.get("incomplete")
                _lead(doc, names, key, c, lead, li == 0, last, labels)
                for fid in lead.get("figs", []):
                    if fid not in cited:
                        cited.append(fid)
            if c.get("incomplete"):
                q = doc.add_paragraph()
                q.paragraph_format.left_indent = Inches(HANG)
                q.paragraph_format.first_line_indent = Inches(-HANG)
                q.paragraph_format.tab_stops.add_tab_stop(Inches(HANG))
                q.paragraph_format.space_after = Pt(5)
                _font(q.add_run("\u2013\t"), 10, bold=True)
                _font(q.add_run(c.get("incomplete_note", "[the other lead is missing in the original]")),
                      9, italic=True, color=GREY)
        for fid in key.get("figs", []):
            if fid not in cited:
                cited.append(fid)
        _plate(doc, names, spec, cited)

    _tail(doc)
    # finished documents sit together in keys/; keys/<doc_id>/ holds only the working files
    target = target or keys_dir() / (spec.get("file") or f"{spec['doc_id']} - keys.docx")
    target.parent.mkdir(parents=True, exist_ok=True)
    doc.save(target)
    if pdf:
        to_pdf(target)
    return target


def to_pdf(docx: Path) -> Path:
    """A PDF beside the .docx, for checking the layout: LibreOffice if it runs, else Microsoft
    Word through AppleScript (macOS)."""
    out = docx.with_suffix(".pdf")
    if shutil.which("soffice") and subprocess.run(
            ["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(docx.parent), str(docx)],
            capture_output=True).returncode == 0 and out.exists():
        return out
    box = Path.home() / "Library/Containers/com.microsoft.Word/Data"     # Word's sandbox
    tmp = box / f"guaminsects-key-{os.getpid()}.pdf"
    script = f"""
    tell application "Microsoft Word"
        open POSIX file "{docx}"
        save as active document file name "{tmp}" file format format PDF
        close active document saving no
    end tell"""
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=180)
    if r.returncode or not tmp.exists():
        raise RuntimeError("no PDF: LibreOffice is not working and Word said: " + r.stderr.strip())
    shutil.move(tmp, out)
    return out
