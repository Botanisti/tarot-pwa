"""
build_dataset.py — Rakentaa koulutusdatasetin yhdestä skannauksesta/kortti.

Lähde:  ../data/images/<id>.webp   (78 korttia, tiedostonimen kanta = luokka)
Tulos:  ./dataset/train/<id>/*.jpg ja ./dataset/val/<id>/*.jpg

Koska aitoja puhelinkuvia ei ole, simuloimme kameralla otetun kuvan:
kortti liimataan satunnaiselle taustalle, perspektiivi/kierto/valaistus/kohina/
JPEG-pakkaus + osittainen peitto. Näin malli oppii tunnistamaan kortin
vaihtelevissa olosuhteissa eikä vain täydellisen skannauksen.

Geometriset + värimuunnokset: albumentations (vakaat transformit).
Kohina / JPEG / occlusion: oma numpy/PIL-toteutus (versioriippumaton).

Aja:  python build_dataset.py            # oletukset
      python build_dataset.py --train 200 --val 30 --size 224
"""
from __future__ import annotations

import argparse
import random
import shutil
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from tqdm import tqdm

import albumentations as A

HERE = Path(__file__).resolve().parent
SRC_DIR = (HERE / ".." / "data" / "images").resolve()
OUT_DIR = HERE / "dataset"


# ----------------------------------------------------------------------------
# Taustan generointi (simuloi pöytää/kättä/seinää kortin takana)
# ----------------------------------------------------------------------------
def make_background(size: int, rng: random.Random) -> np.ndarray:
    """Palauttaa satunnaisen RGB-taustan (size x size, uint8)."""
    kind = rng.random()
    if kind < 0.35:
        # Tasainen sävy + kevyt kohina
        base = np.array([rng.randint(20, 235) for _ in range(3)], dtype=np.float32)
        bg = np.ones((size, size, 3), np.float32) * base
        bg += np.random.normal(0, 8, bg.shape)
    elif kind < 0.7:
        # Lineaarinen gradientti kahden sävyn välillä
        c1 = np.array([rng.randint(0, 255) for _ in range(3)], np.float32)
        c2 = np.array([rng.randint(0, 255) for _ in range(3)], np.float32)
        t = np.linspace(0, 1, size, dtype=np.float32)
        if rng.random() < 0.5:
            t = t[:, None, None]
        else:
            t = t[None, :, None]
        bg = c1 * (1 - t) + c2 * t
        bg = np.broadcast_to(bg, (size, size, 3)).copy()
        bg += np.random.normal(0, 6, bg.shape)
    else:
        # Karkea värikohina sumennettuna (puumainen/kangasmainen pinta)
        small = np.random.randint(0, 256, (size // 16, size // 16, 3), np.uint8)
        bg = cv2.resize(small, (size, size), interpolation=cv2.INTER_LINEAR).astype(np.float32)
        bg = cv2.GaussianBlur(bg, (0, 0), sigmaX=rng.uniform(2, 6))
    return np.clip(bg, 0, 255).astype(np.uint8)


def paste_card_on_bg(card: Image.Image, size: int, rng: random.Random) -> np.ndarray:
    """Kierrä kortti, skaalaa ja liimaa satunnaiseen kohtaan taustaa."""
    # Kierto pienellä kulmalla (expand=True säilyttää kortin reunat)
    angle = rng.uniform(-18, 18)
    rotated = card.rotate(angle, expand=True, resample=Image.BICUBIC)

    # Skaalaa niin, että pidempi sivu on osa ruutua (kortti ei aina täytä kuvaa)
    frac = rng.uniform(0.5, 0.95)
    target = int(size * frac)
    w, h = rotated.size
    scale = target / max(w, h)
    new_w, new_h = max(1, int(w * scale)), max(1, int(h * scale))
    rotated = rotated.resize((new_w, new_h), Image.BICUBIC).convert("RGBA")

    bg = make_background(size, rng)
    canvas = Image.fromarray(bg).convert("RGBA")

    max_x = max(0, size - new_w)
    max_y = max(0, size - new_h)
    x = rng.randint(0, max_x) if max_x > 0 else 0
    y = rng.randint(0, max_y) if max_y > 0 else 0
    canvas.alpha_composite(rotated, (x, y))
    return np.array(canvas.convert("RGB"))


# ----------------------------------------------------------------------------
# Manuaaliset (versioriippumattomat) lisäykset: kohina, JPEG, occlusion
# ----------------------------------------------------------------------------
def add_noise(img: np.ndarray, rng: random.Random) -> np.ndarray:
    sigma = rng.uniform(3, 18)
    noisy = img.astype(np.float32) + np.random.normal(0, sigma, img.shape)
    return np.clip(noisy, 0, 255).astype(np.uint8)


def jpeg_recompress(img: np.ndarray, rng: random.Random) -> np.ndarray:
    q = rng.randint(35, 92)
    ok, enc = cv2.imencode(".jpg", cv2.cvtColor(img, cv2.COLOR_RGB2BGR),
                           [cv2.IMWRITE_JPEG_QUALITY, q])
    if not ok:
        return img
    dec = cv2.imdecode(enc, cv2.IMREAD_COLOR)
    return cv2.cvtColor(dec, cv2.COLOR_BGR2RGB)


def random_occlusion(img: np.ndarray, rng: random.Random, n: int = 2) -> np.ndarray:
    """Pari satunnaista laatikkoa (sormi/varjo/heijastus)."""
    h, w = img.shape[:2]
    out = img.copy()
    for _ in range(rng.randint(0, n)):
        bw = rng.randint(w // 12, w // 4)
        bh = rng.randint(h // 12, h // 4)
        x = rng.randint(0, max(1, w - bw))
        y = rng.randint(0, max(1, h - bh))
        color = [rng.randint(0, 255) for _ in range(3)]
        alpha = rng.uniform(0.3, 0.9)
        patch = out[y:y + bh, x:x + bw].astype(np.float32)
        patch = patch * (1 - alpha) + np.array(color, np.float32) * alpha
        out[y:y + bh, x:x + bw] = np.clip(patch, 0, 255).astype(np.uint8)
    return out


# ----------------------------------------------------------------------------
# Albumentations: vakaat geometriset + värimuunnokset
# ----------------------------------------------------------------------------
def build_aug(strong: bool) -> A.Compose:
    p = 0.7 if strong else 0.3
    return A.Compose([
        A.Perspective(scale=(0.02, 0.09), border_mode=cv2.BORDER_REPLICATE, p=p),
        A.Affine(scale=(0.92, 1.08), shear=(-6, 6),
                 translate_percent=(0.0, 0.04),
                 border_mode=cv2.BORDER_REPLICATE, p=p),
        A.RandomBrightnessContrast(brightness_limit=0.28, contrast_limit=0.28, p=0.8),
        A.HueSaturationValue(hue_shift_limit=8, sat_shift_limit=20,
                             val_shift_limit=12, p=0.5),
        A.RGBShift(r_shift_limit=12, g_shift_limit=12, b_shift_limit=12, p=0.3),
        A.OneOf([
            A.MotionBlur(blur_limit=7),
            A.GaussianBlur(blur_limit=(3, 7)),
        ], p=0.4 if strong else 0.15),
        A.CLAHE(clip_limit=2.0, p=0.15),
    ])


def generate(card: Image.Image, size: int, strong: bool,
             aug: A.Compose, rng: random.Random) -> Image.Image:
    img = paste_card_on_bg(card, size, rng)
    img = aug(image=img)["image"]
    if strong:
        img = random_occlusion(img, rng)
    img = add_noise(img, rng)
    img = jpeg_recompress(img, rng)
    return Image.fromarray(img)


# ----------------------------------------------------------------------------
def main() -> None:
    ap = argparse.ArgumentParser(description="Rakenna tarot-korttien koulutusdataset")
    ap.add_argument("--train", type=int, default=160, help="augmentointeja/kortti (train)")
    ap.add_argument("--val", type=int, default=25, help="augmentointeja/kortti (val)")
    ap.add_argument("--size", type=int, default=224, help="tuloskuvan koko (px)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--clean", action="store_true", help="tyhjennä dataset ensin")
    args = ap.parse_args()

    if not SRC_DIR.exists():
        raise SystemExit(f"Lähdekansiota ei löydy: {SRC_DIR}")

    sources = sorted(SRC_DIR.glob("*.webp"))
    if not sources:
        raise SystemExit(f"Ei .webp-kuvia kansiossa {SRC_DIR}")

    if args.clean and OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)

    rng = random.Random(args.seed)
    np.random.seed(args.seed)

    aug_strong = build_aug(strong=True)
    aug_light = build_aug(strong=False)

    print(f"Lähde: {len(sources)} korttia → {args.train} train + {args.val} val / kortti "
          f"@ {args.size}px")

    for src in tqdm(sources, desc="kortit"):
        label = src.stem
        card = Image.open(src).convert("RGB")
        for split, n, strong, aug in (
            ("train", args.train, True, aug_strong),
            ("val", args.val, False, aug_light),
        ):
            out = OUT_DIR / split / label
            out.mkdir(parents=True, exist_ok=True)
            for i in range(n):
                im = generate(card, args.size, strong, aug, rng)
                im.save(out / f"{label}_{i:04d}.jpg", quality=92)

    n_train = args.train * len(sources)
    n_val = args.val * len(sources)
    print(f"Valmis: {n_train} train + {n_val} val kuvaa → {OUT_DIR}")


if __name__ == "__main__":
    main()
