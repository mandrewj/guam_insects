"""Find the figures on a scanned paper's pages and crop them, whole and panel by panel.

A figure is the drawn area above its caption ("FIGUR 2.—a, ..."; the scan's text layer reads
the word in many ways) and below the last text block over it. A drawn area between text blocks
with no caption the text layer could read is kept too, as figure "u<page>" (uncaptioned).
Panels are the figure's separate drawings (connected ink on a reduced, thickened copy, so
stippling and hatching hold together); specks such as the panel letters join the nearest
drawing, and each panel is cut with the others' ink blanked. Drawings that touch are parted
between the panel letters the text layer read under them, or else between their bodies (what
survives a heavy erosion). Panels take the letters read; otherwise a, b, c in reading order. The letters are
a guess that Claude checks against the caption and the <figure>-check.png overlay.
"""

import json
import re
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

DPI = 300
SCALE = DPI / 72
CAPTION = re.compile(r"^\W{0,3}F\S{2,6}\s*([0-9IlOoS]{1,2})\s*(?:[.,:]?\s*[-—–.]|[.,:]\s*(?=[a-z][.,]))")
LETTER = re.compile(r"^\(?([a-h])[.,)]?$")
DIGITS = str.maketrans({"I": "1", "l": "1", "O": "0", "o": "0", "S": "5"})
INK = 128
MIN_FIGURE = 60           # pt: a gap between text blocks smaller than this is not a figure


def blocks(pdf: Path, page: int) -> tuple[float, float, list[dict]]:
    out = subprocess.run(["pdftotext", "-f", str(page), "-l", str(page), "-bbox-layout",
                          str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    w, h = (float(v) for v in re.search(r'<page width="([\d.]+)" height="([\d.]+)"', out).groups())
    found = []
    for m in re.finditer(r'<block xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">'
                         r"(.*?)</block>", out, re.S):
        wb = [(float(a), float(b), float(c), float(d), _unescape(t)) for a, b, c, d, t in re.findall(
            r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]+)</word>',
            m.group(5))]
        words = [w[4] for w in wb]
        x0, y0, x1, y1 = (float(v) for v in m.groups()[:4])
        text = " ".join(words)
        letters = sum(c.isalpha() for c in text)
        found.append({"box": (x0, y0, x1, y1), "text": text, "words": len(words), "wboxes": wb,
                      "prose": len(words) >= 3 and x1 - x0 > 60 and letters > 0.4 * len(text)})
    return w, h, found


def ocr_blocks(im: Image.Image) -> tuple[float, float, list[dict]]:
    """blocks() for a page with no text layer: Tesseract's blocks on the rendered page, in
    points like pdftotext's."""
    with tempfile.TemporaryDirectory() as tmp:
        im.save(f"{tmp}/p.png")
        out = subprocess.run(["tesseract", f"{tmp}/p.png", "-", "tsv"], capture_output=True,
                             text=True).stdout
    by: dict[int, list] = {}
    for line in out.splitlines()[1:]:
        f = line.split("\t")
        if len(f) < 12 or f[0] != "5" or not f[11].strip():
            continue
        x, y, w, h = (int(v) / SCALE for v in f[6:10])
        by.setdefault(int(f[2]), []).append((x, y, x + w, y + h, f[11]))
    found = []
    for wb in by.values():
        text = " ".join(w[4] for w in wb)
        box = (min(w[0] for w in wb), min(w[1] for w in wb), max(w[2] for w in wb),
               max(w[3] for w in wb))
        letters = sum(c.isalpha() for c in text)
        found.append({"box": box, "text": text, "words": len(wb), "wboxes": wb,
                      "prose": len(wb) >= 3 and box[2] - box[0] > 60 and letters > 0.4 * len(text)})
    return im.size[0] / SCALE, im.size[1] / SCALE, found


def _unescape(s: str) -> str:
    return (s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
            .replace("&quot;", '"').replace("&apos;", "'"))


def render(pdf: Path, page: int, cache: Path) -> Image.Image:
    target = cache / f"p{page:03d}.png"
    if not target.exists():
        cache.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["pdftoppm", "-r", str(DPI), "-gray", "-f", str(page), "-l", str(page),
                            "-png", str(pdf), f"{tmp}/p"], check=True, capture_output=True)
            Path(next(Path(tmp).glob("p*.png"))).rename(target)
    return Image.open(target).convert("L")


def ink_box(im: Image.Image) -> tuple[int, int, int, int] | None:
    return im.point(lambda v: 255 if v < INK else 0).getbbox()


LABEL = re.compile(r"^\W{0,3}F\S{2,6}\.?$")      # "FIGURE" read as a block of its own


def _join_labels(found: list[dict]) -> list[dict]:
    """A caption's 'FIGURE' (and maybe its number) read apart from the rest of its line: put
    them together, block by block to the right, until the caption reads."""
    out = list(found)
    for b in [b for b in found if LABEL.match(b["text"])]:
        while b in out and not CAPTION.match(b["text"]) and b["words"] <= 3:
            y0, y1 = b["box"][1], b["box"][3]
            line = [o for o in out if o is not b and o["box"][2] > b["box"][2]
                    and o["box"][0] > b["box"][0]
                    and min(o["box"][3], y1) - max(o["box"][1], y0) > 0.5 * (y1 - y0)]
            if not line:
                break
            o = min(line, key=lambda o: o["box"][0])
            out.remove(o)
            b.update({"box": (b["box"][0], min(y0, o["box"][1]), max(b["box"][2], o["box"][2]),
                              max(y1, o["box"][3])),
                      "text": b["text"] + " " + o["text"], "words": b["words"] + o["words"],
                      "wboxes": b.get("wboxes", []) + o.get("wboxes", []), "prose": True})
    return out


def regions(w: float, h: float, found: list[dict]) -> list[dict]:
    """Figure areas on one page (in points), each with its caption block if one was read."""
    found = _join_labels(found)
    prose = sorted((b for b in found if b["prose"]), key=lambda b: b["box"][1])
    if not prose:
        return []
    left = min(b["box"][0] for b in prose) - 4
    right = max(b["box"][2] for b in prose) + 4
    first = min(b["box"][1] for b in found)     # the running head and page number come first
    floor = max(b["box"][3] for b in found if b["box"][1] <= first + 15)
    out, used = [], set()
    for i, b in enumerate(prose):
        m = CAPTION.match(b["text"])
        if not m:
            continue
        above = [p["box"][3] for p in prose if p["box"][3] <= b["box"][1] + 1 and p is not b]
        top = max(above + [floor])
        if b["box"][1] - top < 20:
            continue
        caption = b["text"]
        nxt = prose[i + 1] if i + 1 < len(prose) else None
        if nxt and nxt["box"][1] - b["box"][3] < 6 and nxt["text"][:1].islower():
            caption += " " + nxt["text"]
        out.append({"figure": m.group(1).translate(DIGITS).lstrip("0") or "0",
                    "box": (left, top + 2, right, b["box"][1] - 2), "caption": caption})
        used.add(round(top))
    tops = sorted([floor] + [b["box"][3] for b in prose if b["box"][3] > floor])
    for top in tops:                         # uncaptioned drawn areas between text blocks
        below = [b["box"][1] for b in prose if b["box"][1] >= top - 1]
        bottom = min(below) if below else h - 36
        inside = [b for b in found if b["box"][1] >= top - 1 and b["box"][3] <= bottom + 1]
        if (bottom - top >= MIN_FIGURE and round(top) not in used
                and sum(b["words"] for b in inside) <= 8
                and not any(r["box"][1] <= top + 3 and r["box"][3] >= bottom - 3 for r in out)):
            out.append({"figure": None, "box": (left, top + 2, right, bottom - 2), "caption": ""})
    return out


def _components(img: Image.Image) -> tuple[list[list[int]], list[list[tuple[int, int]]]]:
    """8-connected components of the non-zero pixels: (label grid, cells per component)."""
    sw, sh = img.size
    px = img.load()
    label = [[0] * sw for _ in range(sh)]
    comps = []
    for y in range(sh):
        for x in range(sw):
            if px[x, y] and not label[y][x]:
                n = len(comps) + 1
                label[y][x] = n
                stack, cells = [(x, y)], []
                while stack:
                    cx, cy = stack.pop()
                    cells.append((cx, cy))
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            nx, ny = cx + dx, cy + dy
                            if 0 <= nx < sw and 0 <= ny < sh and px[nx, ny] and not label[ny][nx]:
                                label[ny][nx] = n
                                stack.append((nx, ny))
                comps.append(cells)
    return label, comps


def _grow(cells: list, seeds: list[list]) -> list[list]:
    """Split a blob among seed sets: each cell goes to the seed it is reached from first,
    growing through the blob (a geodesic Voronoi)."""
    inside = set(cells)
    owner: dict = {}
    queue = []
    for i, ss in enumerate(seeds):
        for c in ss:
            if c in inside and c not in owner:
                owner[c] = i
                queue.append(c)
    head = 0
    while head < len(queue):
        cx, cy = queue[head]
        head += 1
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                c = (cx + dx, cy + dy)
                if c in inside and c not in owner:
                    owner[c] = owner[(cx, cy)]
                    queue.append(c)
    parts: list[list] = [[] for _ in seeds]
    for c, o in owner.items():
        parts[o].append(c)
    return parts


CORE = 11        # erosion (in reduced pixels) that leaves the body of a drawing, not its legs


def panels(fig: Image.Image, k: int = 6, letters=()) -> list[tuple[tuple, Image.Image, str | None]]:
    """The drawings in a cropped figure: (box, mask, letter) per panel in reading order. Ink blobs
    are found on a 1/k-scale copy whose ink is thickened (stippling and hatching join up). The
    panel letters the text layer read (x, y, letter in figure pixels) name the drawings they lie
    nearest, and split a blob that holds several (drawings that touch): its ink goes to the seed
    it is reached from first, growing through the ink from the point nearest each letter. A blob
    much smaller than the biggest (a panel letter, a stray mark) joins the nearest drawing."""
    w, h = fig.size
    small = fig.resize((max(w // k, 1), max(h // k, 1)), Image.Resampling.BOX)
    ink = small.point(lambda v: 255 if v < 215 else 0).filter(ImageFilter.MaxFilter(5))
    sw, sh = ink.size
    label, comps = _components(ink)
    blobs = [{"cells": c, "size": len(c), "n": i + 1} for i, c in enumerate(comps)]
    if not blobs:
        return []
    biggest = max(b["size"] for b in blobs)
    big = [b for b in blobs if b["size"] >= 0.05 * biggest]
    rest = [b for b in blobs if b["size"] < 0.05 * biggest]

    def box(cells):
        xs = [c[0] for c in cells]
        ys = [c[1] for c in cells]
        return [min(xs), min(ys), max(xs) + 1, max(ys) + 1]

    def gap(bx, x, y):
        return (max(bx[0] - x, 0, x - bx[2]) ** 2 + max(bx[1] - y, 0, y - bx[3]) ** 2)

    for b in big:
        b["box"] = box(b["cells"])
        b["letters"] = []
    for lx, ly, ch in letters:
        x, y = lx / k, ly / k
        min(big, key=lambda b: gap(b["box"], x, y))["letters"].append((x, y, ch))
    _, cores = _components(ink.filter(ImageFilter.MinFilter(CORE)))
    top = max((len(c) for c in cores), default=0)
    cores = [c for c in cores if len(c) >= 0.2 * top]
    pieces = []
    for b in big:
        ls = b["letters"]
        if len(ls) >= 2:              # drawings that touch, named by their letters
            seeds = [[min(b["cells"], key=lambda c: (c[0] - x) ** 2 + (c[1] - y) ** 2)]
                     for x, y, _ in ls]
            for cells, (_, _, ch) in zip(_grow(b["cells"], seeds), ls, strict=True):
                if cells:
                    pieces.append({"cells": cells, "letter": ch})
            continue
        mine = [c for c in cores if label[c[0][1]][c[0][0]] == b["n"]
                and len(c) >= 0.08 * b["size"]]          # a body, not a fringe of hairs
        if len(mine) >= 2:            # touching drawings: split between their bodies
            for cells in _grow(b["cells"], mine):
                if cells:
                    pieces.append({"cells": cells, "letter": None})
            continue
        pieces.append({"cells": b["cells"], "letter": ls[0][2] if ls else None})
    for p in pieces:
        p["box"] = box(p["cells"])
    for b in rest:                                    # letters, specks: to the nearest drawing
        bx = box(b["cells"])
        cx, cy = (bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2
        near = min(pieces, key=lambda p: gap(p["box"], cx, cy))
        near["cells"] = near["cells"] + b["cells"]
        near["box"] = [min(near["box"][0], bx[0]), min(near["box"][1], bx[1]),
                       max(near["box"][2], bx[2]), max(near["box"][3], bx[3])]
    rows: list[list] = []
    for p in sorted(pieces, key=lambda p: p["box"][1]):
        for row in rows:
            r_top = min(r["box"][1] for r in row)
            r_bot = max(r["box"][3] for r in row)
            overlap = min(r_bot, p["box"][3]) - max(r_top, p["box"][1])
            if overlap > 0.4 * (p["box"][3] - p["box"][1]):
                row.append(p)
                break
        else:
            rows.append([p])
    out = []
    for p in [p for row in rows for p in sorted(row, key=lambda p: p["box"][0])]:
        mask = Image.new("L", (sw, sh), 0)
        mp = mask.load()
        for x, y in p["cells"]:
            mp[x, y] = 255
        mask = mask.filter(ImageFilter.MaxFilter(3)).resize((w, h), Image.Resampling.NEAREST)
        x0, y0, x1, y1 = p["box"]
        bx = (max(x0 * k - k, 0), max(y0 * k - k, 0), min(x1 * k + k, w), min(y1 * k + k, h))
        out.append((bx, mask, p["letter"]))
    return out


def cut(fig: Image.Image, box: tuple, mask: Image.Image) -> Image.Image:
    """One panel: its box, with every other panel's ink blanked out."""
    white = Image.new("L", fig.size, 255)
    return Image.composite(fig, white, mask).crop(box)


def find(pdf: Path, out_dir: Path, pages: range | None = None, pad: int = 12) -> list[dict]:
    out_dir.mkdir(parents=True, exist_ok=True)
    cache = out_dir / "pages.nosync"     # page renders: rebuilt on demand, so iCloud skips them
    n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(
        ["pdfinfo", str(pdf)], capture_output=True, text=True).stdout).group(1))
    figs = []
    for page in pages or range(1, n + 1):
        w, h, found = blocks(pdf, page)
        im = None
        if not any(b["words"] for b in found):      # a scan without a text layer
            im = render(pdf, page, cache)
            w, h, found = ocr_blocks(im)
        areas = regions(w, h, found)
        if not areas:
            continue
        im = im or render(pdf, page, cache)
        sx, sy = im.size[0] / w, im.size[1] / h
        for r in areas:
            x0, y0, x1, y1 = r["box"]
            box = (int(x0 * sx), int(y0 * sy), int(x1 * sx), int(y1 * sy))
            ib = ink_box(im.crop(box))
            if ib is None or min(ib[2] - ib[0], ib[3] - ib[1]) < DPI * 0.4:
                continue
            box = (box[0] + ib[0], box[1] + ib[1], box[0] + ib[2], box[1] + ib[3])
            fid = f"{int(r['figure']):02d}" if r["figure"] else f"u{page:03d}"
            stem = f"p{page:03d}-fig{fid}"
            fig = im.crop(box)
            marks = []
            for blk in found:
                for wx0, wy0, wx1, wy1, t in blk.get("wboxes", []):
                    m = LETTER.match(t.strip())
                    x, y = (wx0 + wx1) / 2 * sx - box[0], (wy0 + wy1) / 2 * sy - box[1]
                    if m and 0 <= x < fig.size[0] and 0 <= y < fig.size[1]:
                        marks.append((x, y, m.group(1)))
            ps = panels(fig, letters=marks)
            if not any(min(b[2] - b[0], b[3] - b[1]) >= DPI * 0.4 for b, _, _ in ps):
                continue                  # specks, a stray caption line: no drawing here
            whole = im.crop(_pad(box, pad, im.size))
            whole.save(out_dir / f"{stem}.png")
            check = whole.convert("RGB")
            draw = ImageDraw.Draw(check)
            entry = {"figure": r["figure"], "id": fid, "pdf_page": page, "file": f"{stem}.png",
                     "caption": r["caption"], "panels": [], "letters_read": len(marks)}
            read = [lt for _, _, lt in ps]
            named = all(read) and len(set(read)) == len(read)     # else: reading order
            if len(ps) > 1:
                for i, (pb, mask, lt) in enumerate(ps):
                    letter = lt if named else chr(ord("a") + i)
                    name = f"{stem}{letter}.png"
                    panel = cut(fig, pb, mask)
                    panel = panel.crop(_pad(ink_box(panel) or (0, 0) + panel.size, pad, panel.size))
                    panel.save(out_dir / name)
                    entry["panels"].append({"label": letter, "file": name})
                    draw.rectangle((pb[0] + pad, pb[1] + pad, pb[2] + pad, pb[3] + pad),
                                   outline=(220, 0, 0), width=4)
                    draw.text((pb[0] + pad + 8, pb[1] + pad + 4), letter, fill=(220, 0, 0),
                              font_size=60)
            check.save(out_dir / f"{stem}-check.png")
            figs.append(entry)
    (out_dir / "figures.json").write_text(json.dumps(figs, ensure_ascii=False, indent=1))
    return figs


def _pad(b, pad, size):
    return (max(b[0] - pad, 0), max(b[1] - pad, 0), min(b[2] + pad, size[0]),
            min(b[3] + pad, size[1]))
