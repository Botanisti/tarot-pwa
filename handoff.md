# Handoff — Tarot-sovellus (PWA + korttitunnistus)

> Luovutusdokumentti seuraavalle agentille. Lue tämä kokonaan ennen aloitusta.
> **Koulutat mallin? → lue ensin `ml/HANDOFF-koulutus.md` (oma fokusoitu ohje koko ML-putkelle).**
> Täysi suunnitelma: `C:\Users\jarih\.claude\plans\mun-pit-is-tehd-tarot-precious-pearl.md`
> Digitoinnin yksityiskohdat: `data/work/edistyminen.md`
> Projektimuisti: `C:\Users\jarih\.claude\projects\c--dev-TarotSovellus\memory\`
> **Käyttäjä puhuu suomea — vastaa suomeksi.**

---

## 1. Mitä rakennetaan
Web-pohjainen **PWA**: puhelimen kameralla osoitetaan tarot-korttia → **koneoppiva malli tunnistaa kortin palvelimella** → avaa kortin sivun, jossa kirjan tekstit. Pakka on **mukautettu, Thoth-tyylinen, suomenkielinen, 78 korttia**. Käyttäjän päämäärä: **PWA mahdollisimman kevyt ja nopea mobiilissa.**

## 2. Lukitut päätökset (älä kyseenalaista ilman syytä)
- **Tunnistus:** kuvanluokittelu, siirto-oppiminen MobileNetV3-pohjalla. Päättely **palvelimella**.
- **Koulutus paikallisesti** RTX 3080:lla: **PyTorch + `timm`** → vienti **ONNX**. (TF ei tue GPU:ta natiivi-Windowsilla.)
- **Koulutusdata:** 1 skannaus/kortti + **augmentointi** (`albumentations`).
- **Backend:** FastAPI + **ONNX Runtime** + Pillow, Docker → Hetzner **CX32**, **Caddy**-HTTPS.
- **Frontti:** **Svelte + Vite + vite-plugin-pwa** (keveysprioriteetti). Kamera skaalaa ruudun ~640 px JPEG ennen lähetystä; korttisisältö offline-cachessa.
- HTTPS pakollinen (kamera).

## 3. Rauta
- **Paikallinen kone (koulutus):** i7-12700 (12C/20T), 32 GB RAM, **NVIDIA RTX 3080 10 GB** (CUDA, compute 8.6), Windows 11.
- **Hetzner CX32** (4 vCPU/8 GB): inferenssi + frontti. **Hetzner CCX33** (8 vCPU/32 GB): vara.

## 4. Arkkitehtuuri
```
  Paikallinen RTX 3080 ─koulutus(PyTorch)→ tarot.onnx ─deploy→ Hetzner CX32
                                                                    │
[ Svelte-PWA (puhelin) ] ─~640px JPEG, HTTPS→ [ FastAPI+ONNX Runtime ]┘
   kamera, selailu, sivut                       POST /recognize → {card_id, confidence, top3}
   offline-cache korteille
```

---

## 5. NYKYTILA (per 2026-06-17)

### ✅ VALMIS: mallin koulutus (Vaiheet C+D ajettu) — 2026-06-17
- **Dataset** rakennettu (`build_dataset.py --clean`): 78 luokkaa, **12 480 train + 1 950 val** (160/25 per kortti @224px).
- **Koulutus** (`train.py`, RTX 3080, mobilenetv3_large_100, 15 epochia, AMP): **val top1 = 1.0000, top3 = 1.0000**.
  ⚠️ Val on synteettistä (samasta yhdestä skannauksesta augmentoitua) → **yliarvioi** todellisen tarkkuuden.
- **Viety:** `models/tarot.onnx` (opset 17, dyn. batch, 16,4 MB) + `models/labels.json` (78 luokkaa, ImageFolder-järjestys, ImageNet mean/std). ONNX↔torch-ero **5,0e-06 (OK)**.
- **Backend verifioitu:** `GET /health` → `{model_loaded:true, num_labels:78}`. Päästä-päähän-itsetesti (`ml/selftest_recognize.py`, syöttää puhtaat skannaukset `/recognize`:lle): **76/78 oikein (top-1 97,4 %), molemmat virheet oikein top-3:ssa** (lantit 9↔10, maljat prinsessa↔ritari — samankaltaiset pikku arkaanit).
- ⚠️ **Luottamukset matalia puhtailla skannauksilla** (40/78 < 0,5). Syy: **jakaumaero** — koulutus liimaa kortin *taustalle* (50–95 % ruudusta, kierto/perspektiivi), kun taas backendin keskileikkaus puhtaasta täysiruutuskannauksesta antaa taustattoman, reunoista leikatun kortin. Aidot puhelinkuvat (kortti osana ruutua + tausta) ovat lähempänä koulutusjakaumaa → todennäköisesti parempi luottamus, mutta **tämä on vielä vahvistamatta**.
- 🔲 **AVOIN, DoD-kohta:** aitoja puhelinkuvia ei vielä testattu (käyttäjä toimittaa). Tämä on ratkaiseva tarkistus. Jos luottamus/tarkkuus aidoilla kuvilla on heikko: ks. `ml/HANDOFF-koulutus.md` §7 (lisää realismia augmentointiin / lisää aitoja kuvia / nosta frac→1.0, jotta lähikuvat tulevat jakaumaan).
- Asennettu globaaliin Python 3.10:een: timm 1.0.27, albumentations **2.0.8**, onnx 1.22, fastapi/uvicorn/python-multipart. **Korjaus:** `build_dataset.py` `build_aug` käytti albumentations 1.x -nimiä (`pad_mode`/`mode`); päivitetty `border_mode`:ksi (2.x), muuten reunatäyttö olisi mennyt mustaksi (BORDER_CONSTANT) eikä BORDER_REPLICATE:ksi.

### ✅ VALMIS: korttikuvien kartoitus (Vaihe A) — 78/78
- 86 skannaussivua (`Kortit1-4.pdf`) renderöity (`data/work/cards_raw/`, 150 dpi) ja kartoitettu kortteihin painettujen nimien perusteella.
- **Kaikki 78 korttia** sai kuvan → `data/images/<id>.webp` (oikein käännetyt, sisältö-bbox-rajatut, pidempi sivu 1000 px, ~5.8 MB / ka 72 kB).
- `kuvatiedosto`-kenttä (`<id>.webp`) täytetty sekä `data/cards.json`:iin että `data/cards/*.json`:iin (validointi: 78/78 OK).
- Kartoitus dokumentoitu: `data/work/card_image_map.json` (id → lähdesivu + kierto). Skriptit: `data/work/{make_images,fill_kuvatiedosto,contact_sheet}.py`. Orientaatio varmistettu tarkistusarkeista `data/work/contact_{A,B}.png` (kaikki pystyssä OK).
- 86 sivua = 77 korttia + 4 duplikaattia (haalistuneet toistot) + 5 ei-korttia (pöytä, kirjan sivu, Samsung-puhelin). Ei "~8 ylimääräistä Maagikkoa" kuten arveltiin.
- `miekat-8-hairinta` (Häirintä) puuttui alkuperäisistä skannauksista; käyttäjä toimitti sen erikseen (`data/intake/skannaukset/Kortit5-miekat-8-hairinta.pdf`) → lisätty 2026-06-17. **Kaikki 78 korttia nyt valmiina.**

### ✅ VALMIS: kirjan tekstien digitointi
- **Kaikki 78 korttia** jäsennetty: `data/cards/*.json` (22 suurta arkaania + Sauvat/Maljat/Miekat/Lantit, 14/maa).
- **`data/cards.json`** (215 KB) koottu = sovelluksen sisällön **totuuden lähde**. Rakenne: `{ pakka, korttimaara, maat:[4 maajohdantoa], kortit:[78, järjestyksessä] }`.
- Maajohdannot myös erikseen: `data/suits/{sauvat,maljat,miekat,lantit}.json`.

**Korttiskeema** (per kortti):
`id, numero, nimi, kategoria, avainsanat[], yhteys_tyyppi (astrologinen|elementaalinen), yhteys, kuvaus, neuvo, johtopaatokset, kaanteinen_merkitys, kysymys, meditaatio, kuvatiedosto (`<id>.webp`, täytetty 78/78), kirjan_sivut, lahde`

id-konventio: suuri arkaani `00-narri`..`21-maailmankaikkeus`; pikku arkaani `<maa>-<rank>` esim. `sauvat-ritari`, `sauvat-assa`, `sauvat-2-herruus` … `lantit-10-rikkaus`.

### Lähdeaineisto (käyttäjä toimittanut)
- `data/intake/kirja-sivut/TarotKirja1.pdf` (62 s.) + `Tarotkirja2.pdf` (131 s.) = kirjan tekstit (jo digitoitu).
- `data/intake/skannaukset/Kortit1-4.pdf` = **86 korttikuvaa** (1 kortti/sivu, ~2300×3700 px). ✅ Kartoitettu (ks. yllä).
- Renderöidyt sivut: `data/work/pages/*.png` (200 dpi), tarkistuskuvat `data/work/verify/`. Nämä ovat väliaikaisia (voi poistaa / gitignore).

---

## 6. SEURAAVAT VAIHEET (järjestyksessä)

**Vaihe A — Korttikuvien kartoitus ✅ VALMIS** (ks. kohta 5). Kaikki 78 korttia + kuvat valmiina.

**Vaihe B — Projektin runko ✅ VALMIS** (2026-06-17). `.gitignore`, `.gitattributes`, `README.md`, kansiot `ml/ backend/ frontend/`, `git init` tehty (repo alustettu, files staged — **ei vielä committia**, tee kun haluat).
**Vaihe C — `ml/build_dataset.py` ✅ VALMIS.** Lähde `data/images/<id>.webp` (78, tiedostonimi = luokka). Liimaa kortin satunnaiselle taustalle + perspektiivi/kierto/valo/kohina/JPEG/occlusion → `ml/dataset/{train,val}/<id>/*.jpg`. Oletus 160 train + 25 val / kortti @224px. Albumentations (vakaat transformit) + oma numpy-kohina/JPEG. **✅ Ajettu 2026-06-17** → `ml/dataset/{train,val}` (12 480 + 1 950 kuvaa). `build_aug` korjattu albumentations 2.x:lle (`border_mode`).
**Vaihe D — `ml/train.py` ✅ VALMIS + AJETTU (2026-06-17).** timm MobileNetV3 (pretrained), AMP, AdamW+cosine, label smoothing, paras val top1 → vie `models/tarot.onnx` (opset17, dyn. batch) + `models/labels.json` (luokkajärjestys + ImageNet mean/std). Sis. ONNX↔torch-verifioinnin. **Tulos: val top1 = 1.0000** (synteettinen, yliarvioi). `models/tarot.onnx` + `labels.json` syntyivät. Ks. tulokset ja caveatit kohdasta 5.
**Vaihe E — `backend/app.py` ✅ VALMIS + AJETTU (2026-06-17).** FastAPI + ONNX Runtime (CPU). `GET /health`, `POST /recognize` (multipart→{card_id,confidence,top3}). Esikäsittely = koulutuksen val-muunnos (resize1.14×+centercrop+norm). Lukee `MODEL_DIR` (oletus `../models`); palauttaa 503 jos mallia ei vielä ole. `Dockerfile` (python3.11-slim, CPU). **Käynnistyy, malli latautuu, `/recognize` toimii (itsetesti 76/78).**
**Vaihe F — `frontend/` (Svelte-PWA) ✅ VALMIS (kääntyy).** Svelte 5 + Vite + vite-plugin-pwa. Hash-reititin (Home/Card/Camera/Search), `cards.json` bundlattu (offline), kuvat `/cards/*.webp` (runtime CacheFirst). Kamera: getUserMedia→640px JPEG→`/api/recognize`→top3→avaa kortti. `npm run build` OK (83 kB gzip JS, SW generoitu). `scripts/sync-data.mjs` kopioi `data/`→frontend (ajetaan auto ennen dev/build). **Backend tarvitaan livenä jotta kamera tunnistaa** (dev-proxy `/api`→localhost:8000). Kamera vaatii HTTPS:n puhelimessa (localhost OK).
**Vaihe G — Deploy (seuraavaksi):** Docker CX32:lle + Caddy-HTTPS, siirrä `models/tarot.onnx`. Caddy: staattinen `frontend/dist` + reverse-proxy `/recognize`→FastAPI:8000. Aseta frontin `VITE_API_BASE`/proxy tuotantoon.

### Ajojärjestys mallin saamiseksi tuotantoon
1. `pip install -r ml/requirements.txt`
2. `python ml/build_dataset.py` → `ml/dataset/`
3. `python ml/train.py` → `models/tarot.onnx` + `models/labels.json` (tavoite val top1 ≥ ~95 %; HUOM val on synteettistä → testaa aidoilla puhelinkuvilla)
4. `pip install -r backend/requirements.txt && uvicorn app:app` (backend-kansiossa) → testaa `curl -F file=@kuva.jpg localhost:8000/recognize`
5. `cd frontend && npm install && npm run dev` → selaa localhostissa, testaa kamera (backend päällä)

---

## 7. TÄRKEÄT SUDENKUOPAT (opittu kantapään kautta)
- **`pdftoppm`/poppler EI asennettu** → Read-työkalu ei avaa PDF:iä suoraan. Renderöi **PyMuPDF**:llä (asennettu): `import fitz; fitz.open(pdf).load_page(i).get_pixmap(dpi=200).save(out)`.
- **Käytä Windows-polkuja Pythonissa** (`C:/dev/...`), EI `/c/...` (Python ei ymmärrä bashin polkuja). Konsolin UTF-8: `export PYTHONIOENCODING=utf-8`.
- **Skannauksissa on duplikaatteja JA väärää järjestystä** — älä luota skannausjärjestykseen. Lue aina sivunumero kuvasta. (Esim. kirjan sivu 153 oli skannattu loppuun b2_p131.)
- **OCR ei kelpaa suomeen:** EasyOCR ei tue suomea ja sekoittaa rivijärjestyksen; Surya-asennus jäi kesken. Teksti luettiin **agentin omalla vision-kyvyllä** (tarkin). Asennetut paketit (easyocr, surya-ocr, pymupdf) ovat levyllä mutta vain PyMuPDF on käytössä.
- **Kevyt oikoluku jäljellä:** `13-kuolema.json` kuvaus 2.kpl 1.virke + muutama normalisoitu virke (ks. `edistyminen.md`). Pyydä käyttäjää vilkaisemaan.
- **Skannauksissa eri orientaatiot:** Kortit3/4 ovat vaakasivuja, kortit 90° kierrettyinä (nimi sivussa); osa Kortit1:stä 180° ylösalaisin. Kierrot tallennettu `card_image_map.json`:iin. Sääntö: nimi vasemmalla → kierrä +90° (CCW); nimi oikealla → −90°.
- **Painettu pakka käyttää eri nimiä kuin JSON:** esim. Maagikko-kortissa lukee "Taikuri". Kartoitus tehty roomalaisen numeron / maa+rank-yhdistelmän mukaan, ei pelkän nimen.

## 8. Avoin infra
- Inferenssi-API tarvitsee Python-hostin → **Hetzner CX32** (vahvistettu). Staattinen frontti samalle koneelle Caddyn taakse tai erikseen.

## 9. Verifiointi (kun pipeline rakennettu)
- Malli: top-1/top-3 val-joukolla (tavoite top-1 ≥ ~95 %), testaa aidoilla puhelinkuvilla.
- API: `curl -F file=@testikuva.jpg .../recognize` → oikea card_id.
- Frontti: HTTPS/localhost, salli kamera, osoita korttia → oikea sivu; offline-selailu + Lighthouse-PWA.
