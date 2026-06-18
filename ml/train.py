"""
train.py — Hienosäätää MobileNetV3:n tunnistamaan 78 tarot-korttia.

Lähde:  ./dataset/{train,val}/<id>/*.jpg   (aja ensin build_dataset.py)
Tulos:  ../models/tarot.onnx + ../models/labels.json

- timm + PyTorch, siirto-oppiminen (pretrained ImageNet).
- Sekamuotolaskenta (AMP) RTX 3080:lle.
- Parhaan val top-1:n malli viedään ONNX:ksi (opset 17, dynaaminen batch).
- labels.json sisältää luokkajärjestyksen JA normalisoinnin → backend käyttää samoja.

Aja:  python train.py                       # oletukset
      python train.py --epochs 20 --batch 64 --model mobilenetv3_large_100
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import timm
import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from torchvision import datasets, transforms
from tqdm import tqdm

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "dataset"
MODELS_DIR = (HERE / ".." / "models").resolve()

IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)


def build_loaders(size: int, batch: int, workers: int):
    # Augmentointi on jo "leivottu" datasettiin → tässä kevyt jitter + normalisointi.
    train_tf = transforms.Compose([
        transforms.RandomResizedCrop(size, scale=(0.8, 1.0), ratio=(0.9, 1.1)),
        transforms.ColorJitter(0.1, 0.1, 0.1),
        transforms.ToTensor(),
        transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
    ])
    val_tf = transforms.Compose([
        transforms.Resize(int(size * 1.14)),
        transforms.CenterCrop(size),
        transforms.ToTensor(),
        transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
    ])

    train_ds = datasets.ImageFolder(DATA_DIR / "train", transform=train_tf)
    val_ds = datasets.ImageFolder(DATA_DIR / "val", transform=val_tf)
    assert train_ds.classes == val_ds.classes, "train/val luokat eivät täsmää"

    train_dl = DataLoader(train_ds, batch_size=batch, shuffle=True,
                          num_workers=workers, pin_memory=True, drop_last=True,
                          persistent_workers=workers > 0)
    val_dl = DataLoader(val_ds, batch_size=batch, shuffle=False,
                        num_workers=workers, pin_memory=True,
                        persistent_workers=workers > 0)
    return train_dl, val_dl, train_ds.classes


@torch.no_grad()
def evaluate(model, loader, device) -> tuple[float, float]:
    model.eval()
    top1 = top3 = total = 0
    for x, y in loader:
        x, y = x.to(device), y.to(device)
        logits = model(x)
        _, pred3 = logits.topk(3, dim=1)
        y_ = y.view(-1, 1)
        top1 += (pred3[:, :1] == y_).sum().item()
        top3 += (pred3 == y_).any(dim=1).sum().item()
        total += y.size(0)
    return top1 / total, top3 / total


def export_onnx(model, classes, size, out_dir: Path, model_name: str):
    out_dir.mkdir(parents=True, exist_ok=True)
    model.eval().cpu()
    dummy = torch.randn(1, 3, size, size)
    onnx_path = out_dir / "tarot.onnx"
    torch.onnx.export(
        model, dummy, str(onnx_path),
        input_names=["input"], output_names=["logits"],
        dynamic_axes={"input": {0: "batch"}, "logits": {0: "batch"}},
        opset_version=17, do_constant_folding=True,
    )
    labels = {
        "labels": classes,                # indeksi → kortin id (argmax-järjestys)
        "model": model_name,
        "input_size": size,
        "mean": list(IMAGENET_MEAN),
        "std": list(IMAGENET_STD),
        "layout": "NCHW",
        "color": "RGB",
    }
    (out_dir / "labels.json").write_text(
        json.dumps(labels, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Viety: {onnx_path}")
    print(f"Viety: {out_dir / 'labels.json'} ({len(classes)} luokkaa)")

    # Tarkistus: ONNX Runtime -tulos ≈ torch-tulos
    try:
        import onnxruntime as ort
        sess = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
        with torch.no_grad():
            torch_out = model(dummy).numpy()
        onnx_out = sess.run(None, {"input": dummy.numpy()})[0]
        diff = float(np.abs(torch_out - onnx_out).max())
        print(f"ONNX↔torch maksimiero: {diff:.2e} ({'OK' if diff < 1e-3 else 'TARKISTA'})")
    except Exception as e:  # noqa: BLE001
        print(f"(ONNX-verifiointi ohitettu: {e})")


def main() -> None:
    ap = argparse.ArgumentParser(description="Kouluta tarot-korttitunnistin")
    ap.add_argument("--model", default="mobilenetv3_large_100")
    ap.add_argument("--epochs", type=int, default=15)
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--wd", type=float, default=1e-4)
    ap.add_argument("--size", type=int, default=224)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    if not (DATA_DIR / "train").exists():
        raise SystemExit(f"Datasettiä ei löydy: {DATA_DIR}. Aja ensin build_dataset.py")

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Laite: {device}" + (f" ({torch.cuda.get_device_name(0)})" if device == "cuda" else ""))

    train_dl, val_dl, classes = build_loaders(args.size, args.batch, args.workers)
    print(f"Luokkia: {len(classes)} | train-eriä: {len(train_dl)} | val-eriä: {len(val_dl)}")

    model = timm.create_model(args.model, pretrained=True, num_classes=len(classes)).to(device)

    criterion = nn.CrossEntropyLoss(label_smoothing=0.1)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=args.wd)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=args.epochs)
    scaler = torch.amp.GradScaler(device, enabled=device == "cuda")

    best_top1 = 0.0
    best_state = None
    for epoch in range(1, args.epochs + 1):
        model.train()
        running = 0.0
        pbar = tqdm(train_dl, desc=f"epoch {epoch}/{args.epochs}")
        for x, y in pbar:
            x, y = x.to(device, non_blocking=True), y.to(device, non_blocking=True)
            optimizer.zero_grad(set_to_none=True)
            with torch.autocast(device_type=device, enabled=device == "cuda"):
                loss = criterion(model(x), y)
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            running += loss.item()
            pbar.set_postfix(loss=f"{loss.item():.3f}")
        scheduler.step()

        top1, top3 = evaluate(model, val_dl, device)
        print(f"  epoch {epoch}: train_loss={running / len(train_dl):.3f} "
              f"| val top1={top1:.4f} top3={top3:.4f}")
        if top1 > best_top1:
            best_top1 = top1
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            print(f"  ↑ uusi paras top1={best_top1:.4f}")

    print(f"\nParas val top1: {best_top1:.4f}")
    if best_state is not None:
        model.load_state_dict(best_state)
    export_onnx(model, classes, args.size, MODELS_DIR, args.model)


if __name__ == "__main__":
    main()
