# -*- coding: utf-8 -*-
"""Tayttaa kuvatiedosto-kentan: <id>.webp niille korteille joilla on kuva.
Kohdennettu tekstikorvaus -> sailyttaa alkuperaisen JSON-muotoilun.
miekat-8-hairinta jaa tyhjaksi (ei skannausta)."""
import json, glob, re, os

ROOT = "C:/dev/TarotSovellus"
mapping = json.load(open(ROOT + "/data/work/card_image_map.json", encoding="utf-8"))
have_img = set(mapping["kortit"].keys())   # 77 id:ta joilla kuva

# --- yksittaiset tiedostot data/cards/<id>.json ---
n_files = 0
for f in glob.glob(ROOT + "/data/cards/*.json"):
    cid = os.path.splitext(os.path.basename(f))[0]
    if cid not in have_img:
        continue
    txt = open(f, encoding="utf-8").read()
    new = re.sub(r'("kuvatiedosto":\s*)""', r'\1"' + cid + '.webp"', txt, count=1)
    if new != txt:
        open(f, "w", encoding="utf-8").write(new)
        n_files += 1
print("Yksittaiset tiedostot paivitetty:", n_files)

# --- koottu data/cards.json (rivipohjainen, viimeisin id muistissa) ---
path = ROOT + "/data/cards.json"
lines = open(path, encoding="utf-8").read().split("\n")
last_id = None
id_re = re.compile(r'"id":\s*"([^"]+)"')
kv_re = re.compile(r'^(\s*"kuvatiedosto":\s*)""(,?)\s*$')
changed = 0
for i, ln in enumerate(lines):
    m = id_re.search(ln)
    if m:
        last_id = m.group(1)
        continue
    m2 = kv_re.match(ln)
    if m2 and last_id in have_img:
        lines[i] = f'{m2.group(1)}"{last_id}.webp"{m2.group(2)}'
        changed += 1
open(path, "w", encoding="utf-8").write("\n".join(lines))
print("cards.json kuvatiedosto-kenttia paivitetty:", changed)
