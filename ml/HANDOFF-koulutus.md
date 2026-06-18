# Handoff — Mallin koulutus (tarot-korttitunnistin)

> Luovutusdokumentti koulutuksen tekevälle agentille. Lue kokonaan ennen aloitusta.
> Yleiskuva koko projektista: [`../handoff.md`](../handoff.md). Tämä keskittyy **vain ML-putkeen**.
> **Käyttäjä puhuu suomea — vastaa suomeksi.**

---

## 0. Tehtävä yhdellä lauseella
Kouluta kuvanluokittelija, joka tunnistaa **nämä 78 fyysistä korttia** puhelinkuvasta, ja vie se muotoon
`c:\dev\TarotSovellus\models\tarot.onnx` + `models\labels.json`. Sen jälkeen backend (`../backend/app.py`) ja
frontend osaavat tunnistaa kortin.

Tämä on **suljetun joukon (closed-set) tunnistus**: ei yritetä yleistää eri pakkoihin, vaan tunnistaa juuri
nämä 78 yksilöllistä korttia. Siksi 1 skannaus/kortti + raskas augmentointi riittää lähtökohdaksi.

---

## 1. Lähtötilanne (mitä on jo valmiina)
- **Koodi valmis, ei vielä ajettu:**
  - [`build_dataset.py`](build_dataset.py) — tekee augmentoidun datasetin skannauksista.
  - [`train.py`](train.py) — timm MobileNetV3 → ONNX + labels.json.
  - [`requirements.txt`](requirements.txt) — koulutuksen riippuvuudet.
- **Data valmis:** `..\data\images\<id>.webp` = **78 korttia**, yksi sisältö-bbox-rajattu skannaus per kortti.
  **Tiedostonimen kanta = luokan nimi (id)**, esim. `00-narri.webp`, `sauvat-2-herruus.webp`. Nämä ovat suoraan
  koulutuksen luokkalabelit (78 kpl). Vastaavat sisältötekstit `..\data\cards.json`:ssa (ei tarvita koulutukseen).
- **Backend odottaa** mallia polusta `..\models\` (`MODEL_DIR`). Palauttaa 503 kunnes malli on siellä.

## 2. Rauta ja ympäristö
- **NVIDIA RTX 3080 10 GB** (CUDA, compute 8.6), i7-12700, 32 GB RAM, Windows 11.
- **Jo asennettu ja varmistettu:** `torch 2.8.0+cu128`, CUDA toimii (`torch.cuda.is_available() == True`),
  `onnxruntime 1.23.2`, `numpy`, `Pillow`. Python 3.10.
- **PUUTTUU, asenna ennen ajoa:** `timm`, `albumentations`, `onnx`, `opencv-python-headless`, `tqdm`.
  → `pip install -r requirements.txt` (älä asenna torchia uudelleen — CUDA-buildi on jo paikoillaan;
  jos pip yrittää, requirements sallii olemassa olevan `torch>=2.4`:n).

---

## 3. Ajo vaihe vaiheelta (Windows, projektin juuresta tai ml/-kansiosta)

```powershell
# 1) Riippuvuudet (suositus: venv)
cd C:\dev\TarotSovellus\ml
py -m venv .venv ; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# Konsolin UTF-8, ettei suomalaisia merkkejä mene rikki:
$env:PYTHONIOENCODING = "utf-8"

# 2) Rakenna dataset (78 korttia → ml\dataset\{train,val})
python build_dataset.py            # oletus 160 train + 25 val / kortti @224px (~14 000 kuvaa, muutama min)
#   tarvittaessa: python build_dataset.py --train 200 --val 30 --clean

# 3) Kouluta + vie ONNX
python train.py                    # oletus mobilenetv3_large_100, 15 epochia, batch 64, 224px
#   → C:\dev\TarotSovellus\models\tarot.onnx  +  labels.json
```

GPU:n pitäisi näkyä tulosteessa: `Laite: cuda (NVIDIA GeForce RTX 3080)`. 10 GB riittää hyvin batch 64:lle 224px:llä;
voit nostaa `--batch 96/128` jos haluat nopeuttaa.

---

## 4. Skriptien parametrit ja säätövivut

**build_dataset.py** (lähde `..\data\images`, tulos `.\dataset`):
| lippu | oletus | merkitys |
|---|---|---|
| `--train` | 160 | augmentointeja/kortti train-joukkoon |
| `--val` | 25 | augmentointeja/kortti val-joukkoon |
| `--size` | 224 | tuloskuvan reuna px (sama kuin train `--size`) |
| `--seed` | 42 | toistettavuus |
| `--clean` | – | tyhjentää `dataset/`-kansion ensin |

Augmentointi simuloi puhelinkuvaa: kortti satunnaiselle taustalle + perspektiivi/kierto/valo/värimuutos/kohina/
JPEG-pakkaus/osittainen peitto. (Albumentations vakaat transformit + oma numpy-kohina/JPEG.)

**train.py** (lähde `.\dataset`, tulos `..\models`):
| lippu | oletus | huom |
|---|---|---|
| `--model` | `mobilenetv3_large_100` | kevyt, CX32-CPU-ystävällinen. Vaihtoehto: `mobilenetv3_small_100` (kevyempi), `tf_efficientnetv2_b0` (tarkempi, raskaampi) |
| `--epochs` | 15 | nosta 20–25 jos val ei ole tasaantunut |
| `--batch` | 64 | 10 GB kestää 96–128 |
| `--lr` | 3e-4 | AdamW + cosine |
| `--size` | 224 | pidä samana kuin build_dataset `--size` |
| `--workers` | 4 | DataLoader-prosessit |

train.py: AMP (mixed precision), label smoothing 0.1, tallentaa **parhaan val top-1:n** painot ja vie ne ONNX:ksi.

---

## 5. Odotetut tulosteet
- `C:\dev\TarotSovellus\models\tarot.onnx` (opset 17, dynaaminen batch, input `1×3×224×224` NCHW, RGB).
- `C:\dev\TarotSovellus\models\labels.json`:
  ```json
  { "labels": ["00-narri", "01-maagikko", ...],   // ARGMAX-INDEKSI → kortin id (78 kpl, ImageFolder-järjestys)
    "model": "mobilenetv3_large_100", "input_size": 224,
    "mean": [0.485,0.456,0.406], "std": [0.229,0.224,0.225], "layout": "NCHW", "color": "RGB" }
  ```
  ⚠️ **`labels`-järjestys on kriittinen** — backend mappaa mallin ulostuloindeksin tähän listaan. Älä järjestä uudelleen käsin.
- Lokin lopussa: `ONNX↔torch maksimiero: <pieni> (OK)` — varmistaa että vienti onnistui.

---

## 6. Verifiointi (Definition of Done)
1. **Val-tarkkuus:** tavoite top-1 ≥ ~95 % (näkyy lokissa per epoch).
   ⚠️ **HUOM:** val-joukko on **synteettistä** (samasta yhdestä skannauksesta augmentoitua), joten se
   **yliarvioi** todellisen tarkkuuden. Älä luota pelkkään val-lukuun.
2. **Aidot puhelinkuvat (pakollinen tarkistus):** ota muutamalla kortilla oikea puhelinkuva ja aja backendin kautta:
   ```powershell
   cd C:\dev\TarotSovellus\backend ; pip install -r requirements.txt
   uvicorn app:app --port 8000          # lataa ..\models\tarot.onnx automaattisesti
   curl.exe -F "file=@testikuva.jpg" http://localhost:8000/recognize
   # → {"card_id":"...","confidence":...,"top3":[...]}  — tarkista että card_id on oikea
   ```
   Esikäsittely backendissä = koulutuksen val-muunnos (resize 1.14× + center-crop + ImageNet-norm), joten
   kuvan kannattaa olla kortti suunnilleen keskellä ruutua, kohtuullisessa valossa.
3. **Health:** `GET http://localhost:8000/health` → `{"model_loaded": true, "num_labels": 78}`.

---

## 7. Jos tarkkuus on huono aidoilla kuvilla
Todennäköisin syy: synteettinen augmentointi ei vastaa aitoja kuvausolosuhteita. Kokeile järjestyksessä:
1. **Lisää realismia augmentointiin:** enemmän perspektiiviä/varjoja/heijastuksia (`build_dataset.py` → `build_aug`,
   `make_background`, `random_occlusion`). Aja `build_dataset.py --clean` uudelleen.
2. **Lisää oikeita kuvia:** ota 3–10 puhelinkuvaa per kortti ja pudota ne kansioihin
   `ml\dataset\train\<id>\` (ja muutama `val\<id>\`). Aito data parantaa yleistystä eniten.
3. **Enemmän epocheja / isompi malli:** `--epochs 25` tai `--model tf_efficientnetv2_b0`.
4. **Tarkista esikäsittelyn yhteensopivuus:** backendin resize/crop/norm on vastattava koulutusta
   (jos muutat `--size`, muuta molemmissa; labels.json kuljettaa mean/std/size automaattisesti).

---

## 8. Sudenkuopat
- **Käytä Windows-polkuja** (`C:/dev/...`), EI bashin `/c/...` — Python ei ymmärrä jälkimmäistä.
- **`$env:PYTHONIOENCODING="utf-8"`** ennen ajoa, muuten suomalaiset merkit voivat kaatua konsolissa.
- **Albumentations on versioherkkä** — `build_dataset.py` käyttää tarkoituksella vain vakaita transformeja ja tekee
  kohinan/JPEG:n/peiton itse numpyllä. Jos albumentations-API silti valittaa, päivitä paketti tai katso `build_aug`.
- **`dataset/` ja `*.pt`/checkpointit ovat .gitignoressa** — ne ovat raskaita/generoituja, ei committiin.
  `models/tarot.onnx` + `labels.json` SAA committaa (deploy-artefaktit; `.gitignore` sallii ne, vain väli-`.pt`:t torjutaan).
- **VRAM:** jos `CUDA out of memory`, laske `--batch`. 224px + mobilenetv3 + batch64 ≈ reilusti alle 10 GB, joten OOM on epätodennäköinen.
- **GradScaler:** train.py käyttää uutta `torch.amp.GradScaler`-rajapintaa (torch 2.8-yhteensopiva).

---

## 9. Kun malli on valmis — luovutus eteenpäin
- Malli on jo oikeassa paikassa (`..\models\`), joten backend toimii heti lokaalisti.
- **Deploy (Vaihe G, ei tämän agentin vastuulla mutta hyvä tietää):** `tarot.onnx` + `labels.json` siirretään
  Hetzner CX32:lle, backend Dockerissa (`../backend/Dockerfile`), Caddy HTTPS, frontend `frontend/dist` staattisena.
- Päivitä `..\handoff.md` kohta "NYKYTILA": merkitse koulutus tehdyksi + kirjaa saavutettu val top-1 ja
  havainnot aidoista kuvista.

## 10. Tarkistuslista
- [ ] `pip install -r requirements.txt` ok, `torch.cuda.is_available()` = True
- [ ] `python build_dataset.py` → `ml\dataset\{train,val}` täynnä (78 alikansiota molemmissa)
- [ ] `python train.py` → val top-1 raportoitu, `ONNX↔torch ... (OK)`
- [ ] `models\tarot.onnx` + `models\labels.json` syntyivät (78 labelia)
- [ ] backend käynnistyy, `/health` → model_loaded true
- [ ] vähintään muutama aito puhelinkuva tunnistuu oikein `/recognize`:lla
- [ ] handoff.md päivitetty tuloksilla
