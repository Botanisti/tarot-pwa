# -*- coding: utf-8 -*-
"""Generoi nayttokuvat (data/images/<id>.webp) korttiskannauksista.
Lukee data/work/card_image_map.json. Kierto + sisalto-bbox-rajaus + resize.
"""
import json, os
from PIL import Image
import numpy as np

ROOT = "C:/dev/TarotSovellus"
RAW = ROOT + "/data/work/cards_raw"
OUT = ROOT + "/data/images"
WORK = ROOT + "/data/work"
os.makedirs(OUT, exist_ok=True)

ROT = {"0": None, "90": Image.ROTATE_90, "180": Image.ROTATE_180, "270": Image.ROTATE_270}
LONG = 1000  # pidempi sivu px

def content_bbox(im):
    """Bbox jossa kortti sijaitsee: rivit/sarakkeet joilla riittavasti
    varillista tai tummaa pikselia (valkoinen tausta jatetaan pois)."""
    a = np.asarray(im.convert("RGB")).astype(np.int16)
    mx = a.max(2); mn = a.min(2)
    sat = mx - mn                      # varikkyys
    dark = a.sum(2) < 3 * 205          # tummuus
    mask = (sat > 28) | dark
    h, w = mask.shape
    rows = mask.sum(1) > 0.06 * w
    cols = mask.sum(0) > 0.06 * h
    if rows.sum() < 5 or cols.sum() < 5:
        return None
    y0, y1 = np.argmax(rows), h - np.argmax(rows[::-1])
    x0, x1 = np.argmax(cols), w - np.argmax(cols[::-1])
    # pieni padding
    py = int(0.015 * h); px = int(0.015 * w)
    y0 = max(0, y0 - py); y1 = min(h, y1 + py)
    x0 = max(0, x0 - px); x1 = min(w, x1 + px)
    # turvaraja: jos rajaus liian aggressiivinen, ala rajaa
    if (x1 - x0) < 0.35 * w or (y1 - y0) < 0.35 * h:
        return None
    return (x0, y0, x1, y1)

def main():
    m = json.load(open(WORK + "/card_image_map.json", encoding="utf-8"))
    kortit = m["kortit"]
    done = []
    for cid, (page, rot) in sorted(kortit.items()):
        src = f"{RAW}/{page}.png"
        im = Image.open(src).convert("RGB")
        if ROT[rot] is not None:
            im = im.transpose(ROT[rot])
        bb = content_bbox(im)
        if bb:
            im = im.crop(bb)
        # resize
        w, h = im.size
        s = LONG / max(w, h)
        if s < 1:
            im = im.resize((round(w * s), round(h * s)), Image.LANCZOS)
        im.save(f"{OUT}/{cid}.webp", "WEBP", quality=82, method=6)
        done.append(cid)
    print("Tallennettu", len(done), "kuvaa ->", OUT)

if __name__ == "__main__":
    main()
