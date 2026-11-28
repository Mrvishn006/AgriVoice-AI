"""
Reproducible transfer learning trainer using MobileNetV3-Small (ImageNet pretrained).
Exports a self-contained ONNX model verified against PyTorch, calibrates confidence temperature
on the validation set, and updates disease_class_map.json + Android assets.
"""
from __future__ import annotations

import hashlib
import json
import random
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Optional

import numpy as np
import onnxruntime as ort
import torch
import torch.nn as nn
from PIL import Image, ImageOps
from sklearn.metrics import f1_score
from torch.utils.data import DataLoader, Dataset
from torchvision import models, transforms

ML_ROOT = Path(__file__).resolve().parent.parent
SPLITS_PATH = ML_ROOT / "datasets" / "processed_splits.json"
MODELS_DIR = ML_ROOT / "models"
ONNX_PATH = MODELS_DIR / "crop_doctor_mobilenetv3.onnx"
PT_PATH = MODELS_DIR / "crop_doctor_mobilenetv3.pt"
CLASS_MAP_PATH = ML_ROOT / "disease_class_map.json"
REGISTRY_PATH = ML_ROOT / "model_registry" / "disease_knowledge_registry.json"
TRAIN_METRICS_PATH = ML_ROOT / "training" / "training_metrics.json"
ANDROID_ASSETS_DIR = ML_ROOT.parent.parent / "android" / "app" / "src" / "main" / "assets"


def set_seed(seed: int = 42) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


CACHE_256_DIR = ML_ROOT / "datasets" / "cache_256"


def cache_resized_items(all_items: list[dict]) -> dict[str, str]:
    """One-time parallel downscale (max 320px) so multi-megapixel field photos train 25x faster on CPU."""
    CACHE_256_DIR.mkdir(parents=True, exist_ok=True)
    mapping: dict[str, str] = {}

    def _prepare_one(src_path: str) -> tuple[str, str]:
        h = hashlib.sha1(src_path.encode("utf-8")).hexdigest()[:16]
        dst = CACHE_256_DIR / f"{h}.jpg"
        if not dst.exists():
            with Image.open(src_path) as img:
                rgb = ImageOps.exif_transpose(img).convert("RGB")
                rgb.thumbnail((320, 320), Image.Resampling.BILINEAR)
                rgb.save(dst, format="JPEG", quality=92)
        return src_path, str(dst)

    unique_paths = list({item["path"] for item in all_items})
    with ThreadPoolExecutor(max_workers=8) as pool:
        for src, dst in pool.map(_prepare_one, unique_paths):
            mapping[src] = dst
    return mapping


class CropLeafDataset(Dataset):
    def __init__(self, items: list[dict], class_to_idx: dict[str, int], transform, path_cache: Optional[dict[str, str]] = None) -> None:
        self.items = items
        self.class_to_idx = class_to_idx
        self.transform = transform
        self.path_cache = path_cache or {}

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, idx: int):
        item = self.items[idx]
        p = self.path_cache.get(item["path"], item["path"])
        with Image.open(p) as img:
            rgb = img.convert("RGB")
        tensor = self.transform(rgb)
        label = self.class_to_idx[item["class_id"]]
        return tensor, label


def build_model(num_classes: int) -> nn.Module:
    model = models.mobilenet_v3_small(weights=models.MobileNet_V3_Small_Weights.DEFAULT)
    in_features = model.classifier[-1].in_features
    model.classifier[-1] = nn.Linear(in_features, num_classes)
    return model


def fit_temperature(logits: np.ndarray, labels: np.ndarray) -> float:
    best_t = 1.0
    best_nll = float("inf")
    for t in np.linspace(0.6, 2.5, 39):
        scaled = logits / float(t)
        shifted = scaled - np.max(scaled, axis=1, keepdims=True)
        log_probs = shifted - np.log(np.sum(np.exp(shifted), axis=1, keepdims=True))
        nll = -float(np.mean(log_probs[np.arange(len(labels)), labels]))
        if nll < best_nll:
            best_nll = nll
            best_t = float(t)
    return round(best_t, 3)


def evaluate_split(model: nn.Module, loader: DataLoader, device: torch.device):
    model.eval()
    all_logits = []
    all_labels = []
    with torch.no_grad():
        for x, y in loader:
            x = x.to(device)
            logits = model(x).cpu().numpy()
            all_logits.append(logits)
            all_labels.append(y.numpy())
    logits_cat = np.concatenate(all_logits, axis=0)
    labels_cat = np.concatenate(all_labels, axis=0)
    preds = np.argmax(logits_cat, axis=1)
    acc = float(np.mean(preds == labels_cat))
    macro_f1 = float(f1_score(labels_cat, preds, average="macro", zero_division=0))
    return acc, macro_f1, logits_cat, labels_cat


def main() -> int:
    set_seed(42)
    if not SPLITS_PATH.exists():
        print("ERROR: Run prepare_dataset.py first.")
        return 1

    splits = json.loads(SPLITS_PATH.read_text(encoding="utf-8"))
    classes = splits["classes"]
    num_classes = len(classes)
    class_to_idx = {c["class_id"]: c["index"] for c in classes}

    train_tf = transforms.Compose(
        [
            transforms.RandomResizedCrop(224, scale=(0.65, 1.0)),
            transforms.RandomHorizontalFlip(p=0.5),
            transforms.RandomVerticalFlip(p=0.2),
            transforms.RandomRotation(degrees=20),
            transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.18),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ]
    )
    eval_tf = transforms.Compose(
        [
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ]
    )

    path_cache = cache_resized_items(splits["train"] + splits["val"])
    print(f"Cached {len(path_cache)} resized training/val images for fast CPU training.", flush=True)

    train_ds = CropLeafDataset(splits["train"], class_to_idx, train_tf, path_cache=path_cache)
    val_ds = CropLeafDataset(splits["val"], class_to_idx, eval_tf, path_cache=path_cache)

    train_loader = DataLoader(train_ds, batch_size=32, shuffle=True, num_workers=0)
    val_loader = DataLoader(val_ds, batch_size=32, shuffle=False, num_workers=0)

    # Sqrt-smoothed balanced class weights to counteract class imbalance fairly
    counts = np.array([max(1, c["train_count"]) for c in classes], dtype=np.float32)
    raw_weights = (np.sum(counts) / counts) ** 0.5
    weights_tensor = torch.tensor(raw_weights / np.mean(raw_weights), dtype=torch.float32)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = build_model(num_classes).to(device)
    criterion = nn.CrossEntropyLoss(weight=weights_tensor.to(device), label_smoothing=0.05)

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    best_val_f1 = -1.0
    history = []

    resumed = False
    if PT_PATH.exists():
        try:
            ckpt = torch.load(PT_PATH, map_location="cpu")
            if ckpt["classifier.3.weight"].shape[0] == num_classes:
                model.load_state_dict(ckpt)
                resumed = True
                val_acc0, val_f10, _, _ = evaluate_split(model, val_loader, device)
                best_val_f1 = val_f10
                print(f"Resumed 35-class checkpoint from {PT_PATH.name} | val_acc={val_acc0:.4f} | val_f1={val_f10:.4f}", flush=True)
        except Exception as exc:
            print(f"Checkpoint resume skipped ({exc}); training from scratch.", flush=True)

    if not resumed:
        # Stage 1: Warmup classifier head (freeze features)
        for param in model.features.parameters():
            param.requires_grad = False
        opt_head = torch.optim.AdamW(model.classifier.parameters(), lr=1.5e-3, weight_decay=1e-4)

        print(f"Training MobileNetV3-Small on {device}: {len(train_ds)} train, {len(val_ds)} val, {num_classes} classes", flush=True)
        for epoch in range(1, 4):
            model.train()
            total_loss = 0.0
            for x, y in train_loader:
                x, y = x.to(device), y.to(device)
                opt_head.zero_grad()
                loss = criterion(model(x), y)
                loss.backward()
                opt_head.step()
                total_loss += float(loss.item()) * len(y)
            val_acc, val_f1, _, _ = evaluate_split(model, val_loader, device)
            history.append({"phase": "warmup", "epoch": epoch, "train_loss": round(total_loss / len(train_ds), 4), "val_acc": round(val_acc, 4), "val_macro_f1": round(val_f1, 4)})
            print(f"Warmup Epoch {epoch}/3 | loss={total_loss/len(train_ds):.4f} | val_acc={val_acc:.4f} | val_f1={val_f1:.4f}", flush=True)
            if val_f1 > best_val_f1:
                best_val_f1 = val_f1
                torch.save(model.state_dict(), PT_PATH)

    # Stage 2: Full backbone + classifier fine-tuning
    ft_epochs = 5 if resumed else 10
    for param in model.features.parameters():
        param.requires_grad = True
    opt_full = torch.optim.AdamW(model.parameters(), lr=2.5e-4 if resumed else 3.5e-4, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(opt_full, T_max=ft_epochs)

    for epoch in range(1, ft_epochs + 1):
        model.train()
        total_loss = 0.0
        for x, y in train_loader:
            x, y = x.to(device), y.to(device)
            opt_full.zero_grad()
            loss = criterion(model(x), y)
            loss.backward()
            opt_full.step()
            total_loss += float(loss.item()) * len(y)
        scheduler.step()
        val_acc, val_f1, _, _ = evaluate_split(model, val_loader, device)
        history.append({"phase": "finetune", "epoch": epoch, "train_loss": round(total_loss / len(train_ds), 4), "val_acc": round(val_acc, 4), "val_macro_f1": round(val_f1, 4)})
        print(f"Finetune Epoch {epoch}/{ft_epochs} | loss={total_loss/len(train_ds):.4f} | val_acc={val_acc:.4f} | val_f1={val_f1:.4f}", flush=True)
        if val_f1 > best_val_f1:
            best_val_f1 = val_f1
            torch.save(model.state_dict(), PT_PATH)

    # Load best checkpoint & calibrate temperature on val set
    model.load_state_dict(torch.load(PT_PATH, map_location="cpu"))
    model.to(torch.device("cpu"))
    model.eval()
    val_acc, val_f1, val_logits, val_labels = evaluate_split(model, val_loader, torch.device("cpu"))
    temperature = fit_temperature(val_logits, val_labels)
    print(f"Best Val Acc={val_acc:.4f}, Macro-F1={val_f1:.4f}, Fitted Temperature={temperature}")

    # Export single self-contained ONNX file (legacy TorchScript exporter avoids external .data file)
    dummy = torch.randn(1, 3, 224, 224, dtype=torch.float32)
    torch.onnx.export(
        model,
        dummy,
        str(ONNX_PATH),
        export_params=True,
        opset_version=14,
        do_constant_folding=True,
        input_names=["input"],
        output_names=["logits"],
        dynamic_axes={"input": {0: "batch_size"}, "logits": {0: "batch_size"}},
        dynamo=False,
    )

    # Verify ONNX numerical parity against PyTorch
    sess = ort.InferenceSession(str(ONNX_PATH), providers=["CPUExecutionProvider"])
    with torch.no_grad():
        pt_out = model(dummy).numpy()
    ort_out = sess.run(None, {"input": dummy.numpy()})[0]
    max_diff = float(np.max(np.abs(pt_out - ort_out)))
    print(f"ONNX exported to {ONNX_PATH} ({ONNX_PATH.stat().st_size / (1024*1024):.2f} MB), max_diff={max_diff:.6f}")

    class_map_payload = {
        "version": "1.0.0",
        "architecture": "MobileNetV3-Small (ImageNet Transfer Learning)",
        "input_size": 224,
        "temperature": temperature,
        "confidence_threshold": 0.45,
        "margin_threshold": 0.12,
        "classes": classes,
    }
    CLASS_MAP_PATH.write_text(json.dumps(class_map_payload, indent=2), encoding="utf-8")

    # Sync ONNX model, class map, and registry directly into Android assets
    ANDROID_ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ONNX_PATH, ANDROID_ASSETS_DIR / "crop_doctor_model.onnx")
    shutil.copy2(CLASS_MAP_PATH, ANDROID_ASSETS_DIR / "crop_doctor_labels.json")
    if REGISTRY_PATH.exists():
        shutil.copy2(REGISTRY_PATH, ANDROID_ASSETS_DIR / "disease_knowledge_registry.json")

    TRAIN_METRICS_PATH.write_text(
        json.dumps(
            {
                "best_val_acc": round(val_acc, 4),
                "best_val_macro_f1": round(val_f1, 4),
                "temperature": temperature,
                "onnx_size_bytes": ONNX_PATH.stat().st_size,
                "onnx_pytorch_max_diff": round(max_diff, 8),
                "history": history,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
