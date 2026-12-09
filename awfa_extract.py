"""AWFA ingest step 1 — figure extraction (owner: "mortar first aid with images",
"use opencv", 2026-12-10).

The owner supplied the AWFA First Aid E-Manual Vs7.4 PDF (131 pages, 171
embedded images, clean text layer). This step pulls the FIGURES out as clean
PNG assets for the firstaid wall's image lane:

  1. fitz yields each embedded image's placement rect per page (the honest
     locator — the PDF knows where its own figures sit).
  2. OpenCV does the crop work on a 2x page render: expand the rect to the
     figure's true non-white bbox, trim margins, drop junk (icons, thin
     rules, tiny glyphs) by area + stddev, dedupe by hash (logos repeat).
  3. Survivors land in data/awfa_images/p<N>-<i>.png + an inventory json
     (page, file, pixel size) that awfa_ingest.py maps onto patches via the
     manual's TOC page ranges.

Text is NOT touched here — the text layer is already clean; awfa_ingest.py
reads it straight with fitz.

Run:  python awfa_extract.py "C:/Users/aaron/Downloads/AWFA First Aid E-Manual Vs7.4.pdf"
"""
import hashlib
import json
import os
import sys

import cv2
import fitz  # PyMuPDF

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "data", "awfa_images")
INVENTORY = os.path.join(HERE, "data", "awfa_images.json")

RENDER_DPI = 144          # 2x the usual 72 — clean crops, sane file sizes
MIN_SIDE = 90             # px at render dpi: below this it's an icon/rule
MIN_STD = 6.0             # near-flat crops are banners/spacers, not figures
WHITE_THRESH = 245        # "white" for the bbox trim
PAD = 6                   # px breathing room kept around the figure


def figure_crop(page, rect):
    """One placement rect -> cleaned BGR crop (OpenCV), or None for junk."""
    import numpy as np
    zoom = RENDER_DPI / 72.0
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=rect)
    if pix.width < MIN_SIDE or pix.height < MIN_SIDE:
        return None
    img = np.frombuffer(pix.samples, dtype=np.uint8)
    img = img.reshape(pix.height, pix.width, pix.n)[:, :, :3]  # drop alpha
    img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
    # true bbox of non-white content inside the placement rect
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    mask = cv2.threshold(gray, WHITE_THRESH, 255, cv2.THRESH_BINARY_INV)[1]
    ys, xs = cv2.findNonZero(mask), None
    if ys is None:
        return None
    x0, y0, x1, y1 = cv2.boundingRect(ys)
    h, w = img.shape[:2]
    x0, y0 = max(0, x0 - PAD), max(0, y0 - PAD)
    x1, y1 = min(w, x1 + PAD), min(h, y1 + PAD)
    crop = img[y0:y1, x0:x1]
    if min(crop.shape[:2]) < MIN_SIDE:
        return None                      # icon / thin rule / glyph
    if float(crop.std()) < MIN_STD:
        return None                      # flat banner / spacer
    return crop


def main(pdf_path):
    os.makedirs(OUT_DIR, exist_ok=True)
    doc = fitz.open(pdf_path)
    seen = {}                            # content hash -> existing filename
    inventory = []
    n_junk = 0
    for pno, page in enumerate(doc, start=1):
        for i, img in enumerate(page.get_images(full=True)):
            xref = img[0]
            rects = page.get_image_rects(xref)
            if not rects:
                continue
            rect = rects[0]              # first placement wins
            crop = figure_crop(page, rect)
            if crop is None:
                n_junk += 1
                continue
            ok, buf = cv2.imencode(".png", crop)
            if not ok:
                n_junk += 1
                continue
            digest = hashlib.sha1(buf.tobytes()).hexdigest()[:16]
            if digest in seen:           # same figure placed twice
                inventory.append({"page": pno, "file": seen[digest],
                                  "dup_of_page": True})
                continue
            name = f"p{pno:03d}-{i}.png"
            with open(os.path.join(OUT_DIR, name), "wb") as f:
                f.write(buf.tobytes())
            seen[digest] = name
            inventory.append({"page": pno, "file": name,
                              "w": int(crop.shape[1]), "h": int(crop.shape[0])})
    with open(INVENTORY, "w", encoding="utf-8") as f:
        json.dump(inventory, f, indent=1)
    print(f"figures kept: {sum(1 for e in inventory if not e.get('dup_of_page'))}, "
          f"duplicates: {sum(1 for e in inventory if e.get('dup_of_page'))}, "
          f"junk dropped: {n_junk}")
    print(f"-> {OUT_DIR}")
    print(f"-> {INVENTORY}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else
         r"C:\Users\aaron\Downloads\AWFA First Aid E-Manual Vs7.4.pdf")
