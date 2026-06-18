# Tarot PWA — camera-based card recognition

A mobile-first **Progressive Web App** that recognizes a physical tarot card from a phone
camera and opens that card's page with its meanings. Point the camera at a card → a
server-side image classifier identifies it → the app navigates to the card. The deck is a
custom, Thoth-style, **Finnish-language 78-card deck**.

Full-stack, end-to-end: **data pipeline → model training (PyTorch/timm) → ONNX export →
CPU inference API (FastAPI) → offline-capable Svelte PWA**.

> **Scope of this repo.** This is a public **code & architecture showcase**. The actual card
> *content* — book texts, scanned card artwork, and the trained model (which is derived from
> that artwork) — is withheld for **copyright** reasons. The app therefore does **not** build or
> run as-is from this repo; everything *engineering* (pipeline, models, UI, decisions) is here.
> See [Excluded content](#excluded-content).

---

## What this project demonstrates

- **A complete ML product**, not just a notebook: ingestion → training → export → inference
  service → client, each part deployable.
- **Pragmatic ML on a tiny dataset.** Closed-set recognition of 78 specific cards from **one
  scan per class**, made to generalize with heavy, *realistic* augmentation rather than more data.
- **Production-minded constraints.** A 17 MB model and an **84 kB gzip** JS client that run
  comfortably in **~300–450 MB RAM on a 2-vCPU VPS**.
- **Honest engineering iteration.** The interesting part below isn't the happy path — it's what
  the metrics *hid*, the distribution-shift bug, and the fixes. See [Engineering log](#engineering-log--what-was-observed-and-fixed).

---

## Architecture

```
  Local RTX 3080  ──train (PyTorch + timm)──▶  tarot.onnx  ──deploy──▶  VPS
                                                                          │
  [ Svelte PWA (phone) ] ──~640px JPEG, HTTPS──▶ [ FastAPI + ONNX Runtime ]┘
     camera · browse · card pages                POST /recognize
     offline cache for content                   → { card_id, confidence, top3 }
```

- **Training is offline/local** (NVIDIA RTX 3080, CUDA) and produces a single portable artifact
  (`tarot.onnx` + `labels.json`).
- **Inference is server-side and CPU-only** — small enough to co-host on an existing VPS behind
  a reverse proxy.
- **The client is dumb on purpose**: it downscales the camera frame to ~640px JPEG before upload
  (less bandwidth, faster inference) and caches all card content for offline browsing.

## Tech stack & why

| Layer | Choice | Why |
|---|---|---|
| Recognition | Image classification, **transfer learning on MobileNetV3-Large** (`timm`) | Closed-set problem; a compact backbone is accurate enough and CPU-friendly for cheap hosting. |
| Training | **PyTorch + AMP**, exported to **ONNX** | RTX 3080 locally; ONNX decouples training from serving and avoids a heavy runtime in production. |
| Augmentation | **albumentations** + custom numpy noise/JPEG/occlusion | Turns 1 scan/card into a varied dataset that mimics phone-camera conditions. |
| Inference API | **FastAPI + ONNX Runtime (CPU) + Pillow** | Tiny memory footprint; preprocessing kept byte-for-byte consistent with training. |
| Client | **Svelte + Vite + vite-plugin-pwa** | Minimal runtime, small bundle, installable + offline — the explicit priority was a *light, fast* mobile PWA. |
| Delivery | Docker + reverse proxy (Caddy/nginx), HTTPS | HTTPS is mandatory for camera access; static client + proxied `/recognize`. |

---

## ML pipeline

**Closed-set recognition.** The goal is not to generalize across tarot decks, but to identify
these **78 specific physical cards**. That framing is what makes *one scan per card + heavy
augmentation* a reasonable starting point.

1. **Dataset synthesis** — [`ml/build_dataset.py`](ml/build_dataset.py)
   Each source scan is composited onto a random background with **perspective warp, rotation,
   lighting/colour shift, noise, JPEG compression, and partial occlusion** to imitate a real
   phone shot. Default: **160 train + 25 val per card @224px** → 12 480 train / 1 950 val images.

2. **Training** — [`ml/train.py`](ml/train.py)
   `mobilenetv3_large_100` (ImageNet-pretrained), **AMP**, **AdamW + cosine schedule**, label
   smoothing. Saves the best val-top1 weights and **exports to ONNX** (opset 17, dynamic batch).

3. **Export verification** — the script re-runs the exported graph and asserts the
   **ONNX↔PyTorch max diff** is tiny (measured **5.0e-6**), so serving matches training.

4. **Serving** — [`backend/app.py`](backend/app.py)
   `GET /health`, `POST /recognize` (multipart → `{card_id, confidence, top3}`). Preprocessing
   (`resize 1.14× + center-crop + ImageNet normalize`) is **identical** to the training val
   transform — a common source of silent accuracy loss if it drifts.

---

## Engineering log — what was observed and fixed

The honest part. Each item is a real issue found and resolved during development.

**1. A "perfect" validation score that meant little.**
Validation reached **top-1 = 1.0000**. But the val set is *synthetic* — augmented from the same
single scan as training — so it **overestimates** real accuracy. It was treated as a smoke test
(does the model learn the classes at all?), **not** as evidence of field accuracy.

**2. End-to-end self-test surfaced the real signal — and a distribution-shift bug.**
Feeding clean scans through the live `/recognize` endpoint: **76/78 correct (97.4% top-1)**, and
**both** misses were correct in **top-3** (visually similar minor arcana: *coins 9↔10*,
*cups princess↔knight*). However, **confidences were low** (40/78 under 0.5). Root cause:
**train/serve distribution shift** — training pastes the card onto a *background* with
perspective, while the backend center-crops a *clean, full-frame* scan (no background, edges
cropped). Real phone photos (a card sitting in a scene) should land closer to the training
distribution. **Validating on real phone photos is the next gate** before deploy (see
[Roadmap](#status--roadmap)).

**3. A silent augmentation regression, caught before it poisoned training.**
`albumentations` 1.x→2.x renamed the border parameter (`pad_mode`/`mode` → `border_mode`). With
the old name, edge padding silently falls back to **solid black** (`BORDER_CONSTANT`) instead of
**replicate** — which would have put black borders on *every* augmented image. Fixed to the 2.x
API.

**4. Live-testing UX bugs in the PWA, found by actually using it.**
- *Scroll position leaked across navigation* (hash router): opening a card after scrolling the
  list left you **mid-card**. Fixed by resetting scroll on route change — and added **gallery
  scroll-position restoration** so returning from a card keeps your place in the 78-item list.
- *Sticky tab bar jump on short sections*: switching from a long tab to a short one made the
  document shrink and the scroll **clamp/jump**, hiding the new heading under the sticky bar.
  Fixed with a **measured** scroll (`getBoundingClientRect` of the bar + content) so the new
  section always lands just below the bar, plus a `min-height` to prevent the clamp.

---

## Performance & footprint

| Metric | Value |
|---|---|
| Model | MobileNetV3-Large, **17 MB** ONNX (opset 17, dynamic batch) |
| Client JS | **~84 kB gzip** (241 kB raw), CSS ~2.3 kB gzip |
| PWA precache | 9 entries, ~252 KiB (app shell + content offline) |
| Inference | CPU-only, ~tens of ms per image |
| Server fit | runs on **2 vCPU / 3.7 GB** VPS, backend **~300–450 MB RAM** resident |
| Client upload | camera frame downscaled to **~640 px JPEG** before POST |

---

## Repo structure

```
ml/        ML pipeline (local, GPU)
  build_dataset.py   augment 1 scan/card → train/val
  train.py           timm MobileNetV3 → models/tarot.onnx + labels.json
  selftest_recognize.py   end-to-end check through the API
  HANDOFF-koulutus.md     training run-book + pitfalls
backend/   inference service
  app.py             FastAPI + ONNX Runtime (CPU)
  Dockerfile
frontend/  Svelte + Vite PWA
  src/routes/        Home (gallery) · Card (tabs) · Camera (recognition)
  src/lib/           cards.js (derived fields), hash router, API client
  scripts/sync-data.mjs   copies content from /data into the client build
data/work/ pipeline scripts (image mapping, contact sheets) — content itself excluded
handoff.md            project decisions, data schema, status
```

## Running it (with your own deck)

The pipeline is reproducible if you supply your own `data/cards.json` + `data/images/<id>.webp`
(one scan per card; filename stem = class id). The card schema is documented in
[`handoff.md`](handoff.md).

```bash
# 1) train (GPU)        ml/
pip install -r ml/requirements.txt
python ml/build_dataset.py        # → ml/dataset/{train,val}
python ml/train.py                # → models/tarot.onnx + labels.json

# 2) inference          backend/
pip install -r backend/requirements.txt
uvicorn app:app --host 0.0.0.0 --port 8000     # GET /health · POST /recognize

# 3) client             frontend/
npm install && npm run dev        # camera needs HTTPS (localhost is fine)
```

## Status / roadmap

| Stage | State |
|---|---|
| Card-image mapping (78/78) | ✅ |
| Content digitization (78/78) | ✅ |
| `build_dataset.py` augmentation pipeline | ✅ |
| `train.py` → ONNX (+ export verification) | ✅ |
| `backend/app.py` inference API + Docker | ✅ |
| Svelte PWA (gallery · card · camera) | ✅ |
| **Validate on real phone photos** | ⬜ next gate |
| Deploy (Docker + reverse proxy + HTTPS) | ⬜ |

## Excluded content

Withheld from this public repo for copyright reasons (book is third-party):

- `data/cards.json`, `data/cards/`, `data/suits/` — book texts / card meanings
- `data/images/` — scanned card artwork
- `models/` — the recognition model (trained on the artwork)

Continued development happens in a separate **private** repo where the content is included.

---

*Stack: Svelte 5 · Vite · PWA · FastAPI · ONNX Runtime · PyTorch · timm · albumentations · Docker.*
