# -*- coding: utf-8 -*-
import json, os
from PIL import Image, ImageDraw, ImageFont

ROOT = "C:/dev/TarotSovellus"
IMG = ROOT + "/data/images"
WORK = ROOT + "/data/work"

cards = json.load(open(ROOT + "/data/cards.json", encoding="utf-8"))
ids = [k["id"] for k in cards["kortit"]]

CW, CH = 150, 230   # kuvasolu
PAD, LH = 8, 18     # padding, label-korkeus
COLS = 7
cell_w = CW + PAD
cell_h = CH + LH + PAD

try:
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 12)
except Exception:
    font = ImageFont.load_default()

def make_sheet(subset, path):
    rows = (len(subset) + COLS - 1) // COLS
    W = COLS * cell_w + PAD
    H = rows * cell_h + PAD
    sheet = Image.new("RGB", (W, H), (30, 30, 30))
    d = ImageDraw.Draw(sheet)
    for i, cid in enumerate(subset):
        r, c = divmod(i, COLS)
        x = PAD + c * cell_w
        y = PAD + r * cell_h
        p = f"{IMG}/{cid}.webp"
        if os.path.exists(p):
            im = Image.open(p).convert("RGB")
            im.thumbnail((CW, CH), Image.LANCZOS)
            ox = x + (CW - im.width) // 2
            oy = y + (CH - im.height) // 2
            sheet.paste(im, (ox, oy))
        else:
            d.rectangle([x, y, x + CW, y + CH], outline=(200, 60, 60), width=2)
            d.text((x + 10, y + CH // 2), "PUUTTUU", fill=(230, 120, 120), font=font)
        d.text((x, y + CH + 2), cid[:24], fill=(220, 220, 220), font=font)
    sheet.save(path)
    print("->", path, sheet.size)

make_sheet(ids[:42], WORK + "/contact_A.png")
make_sheet(ids[42:], WORK + "/contact_B.png")
