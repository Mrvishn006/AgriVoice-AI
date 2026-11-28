"""
Preprocess downloaded crop disease datasets with:
1. Corrupt / low-resolution (<48px) image filtering
2. Exact SHA-256 + 64-bit perceptual dHash deduplication (zero train/test leakage)
3. Respecting official train/test splits where available (PlantDoc) + stratified splitting otherwise
4. Writing dataset_manifest.json and processed_splits.json
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Optional

import numpy as np
from PIL import Image, ImageOps
from sklearn.model_selection import StratifiedShuffleSplit

ML_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ML_ROOT / "datasets" / "raw"
OUT_SPLITS = ML_ROOT / "datasets" / "processed_splits.json"
MANIFEST_PATH = ML_ROOT / "dataset_manifest.json"
DOWNLOAD_STATUS_PATH = ML_ROOT / "datasets" / "download_status.json"

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

# Normalized mapping: raw lowercase folder name -> (class_id, crop, disease_name, registry_id)
FOLDER_TO_CLASS: dict[str, tuple[str, str, str, Optional[str]]] = {
    # Tomato (PlantDoc)
    "tomato early blight leaf": ("tomato_early_blight", "Tomato", "Early Blight", "tomato_early_blight"),
    "tomato leaf late blight": ("tomato_late_blight", "Tomato", "Late Blight", "tomato_late_blight"),
    "tomato leaf bacterial spot": ("tomato_bacterial_spot", "Tomato", "Bacterial Leaf Spot", "tomato_bacterial_spot"),
    "tomato mold leaf": ("tomato_leaf_mold", "Tomato", "Leaf Mold", "tomato_leaf_mold"),
    "tomato septoria leaf spot": ("tomato_septoria_leaf_spot", "Tomato", "Septoria Leaf Spot", "tomato_septoria_leaf_spot"),
    "tomato leaf yellow virus": ("tomato_yellow_leaf_curl_virus", "Tomato", "Tomato Yellow Leaf Curl Virus (TYLCV)", "tomato_yellow_leaf_curl_virus"),
    "tomato leaf mosaic virus": ("tomato_mosaic_virus", "Tomato", "Tomato Mosaic Virus", "tomato_mosaic_virus"),
    "tomato two spotted spider mites leaf": ("tomato_spider_mites", "Tomato", "Two-Spotted Spider Mite Infestation", "tomato_spider_mites"),
    "tomato leaf": ("tomato_healthy", "Tomato", "Healthy Leaf", "tomato_healthy"),
    # Potato (PlantDoc)
    "potato leaf early blight": ("potato_early_blight", "Potato", "Early Blight", "potato_early_blight"),
    "potato leaf late blight": ("potato_late_blight", "Potato", "Late Blight", "potato_late_blight"),
    "potato leaf": ("potato_healthy", "Potato", "Healthy Leaf", "potato_healthy"),
    # Maize / Corn (PlantDoc)
    "corn gray leaf spot": ("maize_gray_leaf_spot", "Maize (Corn)", "Gray Leaf Spot (Cercospora)", "maize_gray_leaf_spot"),
    "corn leaf blight": ("maize_northern_leaf_blight", "Maize (Corn)", "Northern / Turcicum Leaf Blight", "maize_northern_leaf_blight"),
    "corn rust leaf": ("maize_common_rust", "Maize (Corn)", "Common Rust", "maize_common_rust"),
    "corn leaf": ("maize_healthy", "Maize (Corn)", "Healthy Leaf", "maize_healthy"),
    # Bell Pepper (PlantDoc)
    "bell_pepper leaf spot": ("pepper_bacterial_spot", "Bell Pepper / Capsicum", "Bacterial Leaf Spot", "pepper_bacterial_spot"),
    "bell_pepper leaf": ("pepper_healthy", "Bell Pepper / Capsicum", "Healthy Leaf", "pepper_healthy"),
    # Soybean & Horticulture crops (PlantDoc)
    "soyabean leaf": ("soybean_leaf_health", "Soybean", "Foliage Screening", "soybean_leaf_health"),
    "squash powdery mildew leaf": ("squash_powdery_mildew", "Squash / Gourd", "Powdery Mildew", None),
    "grape leaf black rot": ("grape_black_rot", "Grape", "Black Rot", None),
    "grape leaf": ("grape_healthy", "Grape", "Healthy Leaf", None),
    "apple scab leaf": ("apple_scab", "Apple", "Apple Scab", None),
    "apple rust leaf": ("apple_cedar_rust", "Apple", "Cedar Apple Rust", None),
    "apple leaf": ("apple_healthy", "Apple", "Healthy Leaf", None),
    "peach leaf": ("peach_healthy", "Peach", "Healthy Leaf", None),
    "cherry leaf": ("cherry_healthy", "Cherry", "Healthy Leaf", None),
    "strawberry leaf": ("strawberry_healthy", "Strawberry", "Healthy Leaf", None),
    "blueberry leaf": ("blueberry_healthy", "Blueberry", "Healthy Leaf", None),
    "raspberry leaf": ("raspberry_healthy", "Raspberry", "Healthy Leaf", None),
    # Chilli (Chilli Leaf Classification CC-BY-4.0)
    "cercospora": ("chilli_cercospora_leaf_spot", "Chilli", "Cercospora (Frogeye) Leaf Spot", "chilli_cercospora_leaf_spot"),
    "murda_complex_mites_trips": ("chilli_murda_mites_thrips", "Chilli", "Murda Complex / Leaf Curl (Thrips & Mites)", "chilli_murda_mites_thrips"),
    "nutritional": ("chilli_nutritional_stress", "Chilli", "Nutritional Deficiency / Chlorosis", "chilli_nutritional_stress"),
    "powdery_mildew": ("chilli_powdery_mildew", "Chilli", "Powdery Mildew", "chilli_powdery_mildew"),
    "healthy": ("chilli_healthy", "Chilli", "Healthy Leaf", "chilli_healthy"),
    # Rice / Paddy (Rice Leaf Disease Dataset)
    "bacterial leaf blight": ("rice_bacterial_leaf_blight", "Paddy (Rice)", "Bacterial Leaf Blight (BLB)", "rice_bacterial_leaf_blight"),
    "brown spot": ("rice_brown_spot", "Paddy (Rice)", "Brown Spot", "rice_brown_spot"),
    "leaf smut": ("rice_leaf_smut", "Paddy (Rice)", "Leaf Smut", "rice_leaf_smut"),
}


def compute_hashes(path: Path) -> Optional[tuple[str, str, int, int]]:
    try:
        raw = path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        with Image.open(path) as img:
            rgb = ImageOps.exif_transpose(img).convert("RGB")
            w, h = rgb.size
            if min(w, h) < 48:
                return None
            small = rgb.convert("L").resize((9, 8), Image.Resampling.BILINEAR)
            arr = np.asarray(small, dtype=np.int16)
            diff = arr[:, 1:] > arr[:, :-1]
            bits = "".join("1" if b else "0" for b in diff.flatten())
            dhash = f"{int(bits, 2):016x}"
        return sha, dhash, w, h
    except Exception:
        return None


def collect_dataset_images() -> tuple[list[dict], list[str], dict]:
    records: list[dict] = []
    unmatched: set[str] = set()
    corrupt_or_small = 0
    dup_exact = 0
    dup_perceptual = 0
    seen_sha: set[str] = set()
    seen_dhash: dict[str, str] = {}

    sources = [
        ("plantdoc", RAW_DIR / "plantdoc", True),
        ("chilli_leaf", RAW_DIR / "chilli_leaf" / "chillies", False),
        ("rice_leaf", RAW_DIR / "rice_leaf" / "Dataset", False),
    ]

    for ds_id, root_path, has_official_split in sources:
        if not root_path.exists():
            # fallback search for subdirectory containing images
            ds_root = RAW_DIR / ds_id
            if ds_root.exists():
                root_path = ds_root
            else:
                continue

        candidates = sorted(p for p in root_path.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_EXTS)
        for img_path in candidates:
            raw_folder = (
                img_path.parent.parent.name
                if img_path.parent.name.strip().lower() == "images"
                else img_path.parent.name
            )
            folder_name = raw_folder.strip().lower()
            meta = FOLDER_TO_CLASS.get(folder_name)
            if meta is None:
                unmatched.add(f"{ds_id}:{raw_folder}")
                continue
            hashes = compute_hashes(img_path)
            if hashes is None:
                corrupt_or_small += 1
                continue
            sha, dhash, w, h = hashes
            if sha in seen_sha:
                dup_exact += 1
                continue
            if dhash in seen_dhash:
                dup_perceptual += 1
                continue
            seen_sha.add(sha)
            seen_dhash[dhash] = str(img_path)

            official_split = None
            if has_official_split:
                parts_lower = [pt.lower() for pt in img_path.parts]
                if "test" in parts_lower:
                    official_split = "test"
                elif "train" in parts_lower:
                    official_split = "train"

            class_id, crop, disease_name, registry_id = meta
            records.append(
                {
                    "path": str(img_path),
                    "dataset": ds_id,
                    "class_id": class_id,
                    "crop": crop,
                    "disease_name": disease_name,
                    "registry_id": registry_id,
                    "official_split": official_split,
                    "width": w,
                    "height": h,
                }
            )

    stats = {
        "corrupt_or_small_skipped": corrupt_or_small,
        "exact_duplicates_removed": dup_exact,
        "perceptual_duplicates_removed": dup_perceptual,
        "unmatched_folders": sorted(unmatched),
    }
    return records, sorted(unmatched), stats


def assign_splits(records: list[dict], min_samples_per_class: int = 8) -> dict:
    # Filter classes with fewer than min_samples_per_class total
    counts = Counter(r["class_id"] for r in records)
    kept = [r for r in records if counts[r["class_id"]] >= min_samples_per_class]
    dropped_rare = {k: v for k, v in counts.items() if v < min_samples_per_class}

    train_items: list[dict] = []
    val_items: list[dict] = []
    test_items: list[dict] = []

    # First handle PlantDoc official train/test strictly to prevent leakage
    official_test = [r for r in kept if r["official_split"] == "test"]
    official_train = [r for r in kept if r["official_split"] == "train"]
    unsplit = [r for r in kept if r["official_split"] is None]

    # Split official_train into 88% train, 12% val stratified
    if official_train:
        y_ot = [r["class_id"] for r in official_train]
        cnt_ot = Counter(y_ot)
        safe_ot = [r for r in official_train if cnt_ot[r["class_id"]] >= 2]
        if len(set(r["class_id"] for r in safe_ot)) >= 2:
            sss = StratifiedShuffleSplit(n_splits=1, test_size=0.12, random_state=42)
            tr_idx, va_idx = next(sss.split(safe_ot, [r["class_id"] for r in safe_ot]))
            for i in tr_idx:
                train_items.append(safe_ot[i])
            for i in va_idx:
                val_items.append(safe_ot[i])

    # Move non-duplicate official_test items straight into test_items
    test_items.extend(official_test)

    # Split unsplit datasets (Chilli, Rice) 75% train, 10% val, 15% test stratified
    if unsplit:
        y_u = [r["class_id"] for r in unsplit]
        sss1 = StratifiedShuffleSplit(n_splits=1, test_size=0.25, random_state=42)
        tr_idx, temp_idx = next(sss1.split(unsplit, y_u))
        for i in tr_idx:
            train_items.append(unsplit[i])
        temp = [unsplit[i] for i in temp_idx]
        y_temp = [r["class_id"] for r in temp]
        sss2 = StratifiedShuffleSplit(n_splits=1, test_size=0.60, random_state=42)
        va_idx, te_idx = next(sss2.split(temp, y_temp))
        for i in va_idx:
            val_items.append(temp[i])
        for i in te_idx:
            test_items.append(temp[i])

    # Ensure every class present in test is also in train (drop classes missing from either split)
    tr_classes = set(r["class_id"] for r in train_items)
    va_classes = set(r["class_id"] for r in val_items)
    te_classes = set(r["class_id"] for r in test_items)
    valid_classes = sorted(tr_classes & va_classes & te_classes)
    valid_set = set(valid_classes)

    train_items = [r for r in train_items if r["class_id"] in valid_set]
    val_items = [r for r in val_items if r["class_id"] in valid_set]
    test_items = [r for r in test_items if r["class_id"] in valid_set]

    return {
        "classes": valid_classes,
        "dropped_rare_or_incomplete_classes": dropped_rare,
        "train": train_items,
        "val": val_items,
        "test": test_items,
    }


def main() -> int:
    records, _, quality_stats = collect_dataset_images()
    if not records:
        print("ERROR: No dataset images found under", RAW_DIR)
        return 1

    split_data = assign_splits(records)
    class_meta = {}
    for item in split_data["train"] + split_data["val"] + split_data["test"]:
        cid = item["class_id"]
        if cid not in class_meta:
            class_meta[cid] = {
                "class_id": cid,
                "crop": item["crop"],
                "disease_name": item["disease_name"],
                "registry_id": item["registry_id"],
                "datasets": set(),
            }
        class_meta[cid]["datasets"].add(item["dataset"])

    class_list = []
    for idx, cid in enumerate(split_data["classes"]):
        m = class_meta[cid]
        class_list.append(
            {
                "index": idx,
                "class_id": cid,
                "crop": m["crop"],
                "disease_name": m["disease_name"],
                "registry_id": m["registry_id"],
                "datasets": sorted(m["datasets"]),
                "train_count": sum(1 for r in split_data["train"] if r["class_id"] == cid),
                "val_count": sum(1 for r in split_data["val"] if r["class_id"] == cid),
                "test_count": sum(1 for r in split_data["test"] if r["class_id"] == cid),
            }
        )

    splits_payload = {
        "classes": class_list,
        "train": split_data["train"],
        "val": split_data["val"],
        "test": split_data["test"],
    }
    OUT_SPLITS.write_text(json.dumps(splits_payload, indent=2), encoding="utf-8")

    download_info = (
        json.loads(DOWNLOAD_STATUS_PATH.read_text(encoding="utf-8"))
        if DOWNLOAD_STATUS_PATH.exists()
        else {}
    )
    dataset_counts: dict[str, dict[str, int]] = defaultdict(lambda: {"train": 0, "val": 0, "test": 0})
    for split_name in ("train", "val", "test"):
        for r in split_data[split_name]:
            dataset_counts[r["dataset"]][split_name] += 1

    manifest = {
        "total_clean_images": len(split_data["train"]) + len(split_data["val"]) + len(split_data["test"]),
        "split_totals": {
            "train": len(split_data["train"]),
            "val": len(split_data["val"]),
            "test": len(split_data["test"]),
        },
        "num_classes": len(class_list),
        "supported_crops": sorted({c["crop"] for c in class_list}),
        "dataset_breakdown": dict(dataset_counts),
        "quality_and_deduplication": quality_stats,
        "dropped_rare_or_incomplete_classes": split_data["dropped_rare_or_incomplete_classes"],
        "classes": class_list,
        "obtained_datasets": download_info.get("obtained_datasets", []),
        "unavailable_or_excluded_datasets": download_info.get("unavailable_or_excluded_datasets", []),
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(
        f"Prepared {manifest['total_clean_images']} clean images across {manifest['num_classes']} classes "
        f"(train={manifest['split_totals']['train']}, val={manifest['split_totals']['val']}, test={manifest['split_totals']['test']})."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
