"""
app.py — FastAPI + ONNX Runtime -inferenssipalvelin tarot-korttitunnistukselle.

Päätepisteet:
  GET  /health      → {status, model_loaded, num_labels}
  POST /recognize   → multipart 'file' (JPEG) → {card_id, confidence, top3:[...]}

Malli ladataan ympäristömuuttujasta MODEL_DIR (oletus ../models).
Esikäsittely vastaa koulutuksen val-muunnosta (Resize 1.14× + CenterCrop + ImageNet-norm).
CPU-only ONNX Runtime → kevyt Hetzner CX32:lle.
"""
from __future__ import annotations

import io
import json
import os
from pathlib import Path

import numpy as np
import onnxruntime as ort
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image

MODEL_DIR = Path(os.environ.get("MODEL_DIR", Path(__file__).resolve().parent / ".." / "models")).resolve()
ONNX_PATH = MODEL_DIR / "tarot.onnx"
LABELS_PATH = MODEL_DIR / "labels.json"
TOP_K = 3

app = FastAPI(title="Tarot-tunnistus", version="1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("ALLOW_ORIGINS", "*").split(","),
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


class Recognizer:
    """Lataa ONNX-malli + labels kerran ja tarjoaa esikäsittelyn + päättelyn."""

    def __init__(self) -> None:
        self.session: ort.InferenceSession | None = None
        self.labels: list[str] = []
        self.input_name: str = "input"
        self.size = 224
        self.mean = np.array([0.485, 0.456, 0.406], np.float32)
        self.std = np.array([0.229, 0.224, 0.225], np.float32)
        self._load()

    def _load(self) -> None:
        if not ONNX_PATH.exists() or not LABELS_PATH.exists():
            print(f"[VAROITUS] Mallia ei löydy ({ONNX_PATH}). /recognize palauttaa 503 "
                  "kunnes malli on koulutettu ja kopioitu models/-kansioon.")
            return
        meta = json.loads(LABELS_PATH.read_text(encoding="utf-8"))
        self.labels = meta["labels"]
        self.size = int(meta.get("input_size", 224))
        self.mean = np.array(meta.get("mean", self.mean), np.float32)
        self.std = np.array(meta.get("std", self.std), np.float32)
        self.session = ort.InferenceSession(str(ONNX_PATH), providers=["CPUExecutionProvider"])
        self.input_name = self.session.get_inputs()[0].name
        print(f"[OK] Malli ladattu: {len(self.labels)} luokkaa, input {self.size}px")

    @property
    def ready(self) -> bool:
        return self.session is not None

    def preprocess(self, raw: bytes) -> np.ndarray:
        try:
            img = Image.open(io.BytesIO(raw)).convert("RGB")
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(400, f"Kuvaa ei voitu lukea: {exc}") from exc
        # Resize lyhyt sivu 1.14× kohdekokoon, sitten keskileikkaus (kuten koulutuksessa)
        target = round(self.size * 1.14)
        w, h = img.size
        scale = target / min(w, h)
        img = img.resize((round(w * scale), round(h * scale)), Image.BILINEAR)
        w, h = img.size
        left, top = (w - self.size) // 2, (h - self.size) // 2
        img = img.crop((left, top, left + self.size, top + self.size))

        arr = np.asarray(img, np.float32) / 255.0
        arr = (arr - self.mean) / self.std
        arr = np.transpose(arr, (2, 0, 1))[None]  # HWC → NCHW
        return np.ascontiguousarray(arr, dtype=np.float32)

    def predict(self, raw: bytes) -> dict:
        if not self.ready:
            raise HTTPException(503, "Mallia ei ole ladattu palvelimelle.")
        x = self.preprocess(raw)
        logits = self.session.run(None, {self.input_name: x})[0][0]
        probs = _softmax(logits)
        idx = np.argsort(probs)[::-1][:TOP_K]
        top = [{"card_id": self.labels[i], "confidence": round(float(probs[i]), 4)} for i in idx]
        return {
            "card_id": top[0]["card_id"],
            "confidence": top[0]["confidence"],
            "top3": top,
        }


def _softmax(x: np.ndarray) -> np.ndarray:
    e = np.exp(x - x.max())
    return e / e.sum()


recognizer = Recognizer()


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "model_loaded": recognizer.ready,
        "num_labels": len(recognizer.labels),
    }


@app.post("/recognize")
async def recognize(file: UploadFile = File(...)) -> dict:
    raw = await file.read()
    if not raw:
        raise HTTPException(400, "Tyhjä tiedosto.")
    return recognizer.predict(raw)
