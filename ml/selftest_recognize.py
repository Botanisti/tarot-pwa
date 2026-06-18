"""
selftest_recognize.py — Päästä-päähän-itsetesti backendille.

Syöttää alkuperäiset puhtaat skannaukset (../data/images/<id>.webp → JPEG)
backendin /recognize-päätepisteeseen ja tarkistaa että card_id == tiedostonimen kanta.

HUOM: Tämä ei korvaa AITOA puhelinkuvatestiä — skannaus on koulutuksen lähde,
joten tämä mittaa lähinnä että ONNX + esikäsittely + label-mappaus ovat ketjuna ehjät.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

import requests
from PIL import Image

HERE = Path(__file__).resolve().parent
IMAGES = (HERE / ".." / "data" / "images").resolve()
URL = "http://localhost:8000/recognize"

srcs = sorted(IMAGES.glob("*.webp"))
if not srcs:
    sys.exit(f"Ei kuvia: {IMAGES}")

ok = 0
fail = 0
low_conf = []
for src in srcs:
    expected = src.stem
    buf = io.BytesIO()
    Image.open(src).convert("RGB").save(buf, format="JPEG", quality=92)
    buf.seek(0)
    r = requests.post(URL, files={"file": (f"{expected}.jpg", buf, "image/jpeg")})
    r.raise_for_status()
    j = r.json()
    got = j["card_id"]
    conf = j["confidence"]
    if got == expected:
        ok += 1
        if conf < 0.5:
            low_conf.append((expected, conf))
    else:
        fail += 1
        print(f"VÄÄRIN: {expected} -> {got} (conf {conf}) top3={[t['card_id'] for t in j['top3']]}")

print(f"\nTulos: {ok}/{len(srcs)} oikein, {fail} väärin.")
if low_conf:
    print(f"Matala luottamus (<0.5) {len(low_conf)} kpl: {low_conf[:10]}")
