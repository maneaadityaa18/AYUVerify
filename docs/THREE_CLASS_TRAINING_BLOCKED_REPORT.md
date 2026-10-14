# AyurVerify — 3-Class (Bel / Ashwagandha / Tulshi) Training Gate Report

**Status:** 🛑 TRAINING BLOCKED
**Date:** 2026-08-21
**Nature:** Read-only verification + blocking decision. No training, no dataset creation, no file modification outside this report.

---

## 1. Executive Summary

The request was to train a separate YOLOv8n 3-class model:

- Class 0 = Bel
- Class 1 = Ashwagandha
- Class 2 = Tulshi

**Training was NOT started.** The mandatory annotation-quality gate (Steps 1–2) **failed** because the current labels STILL contain the repeated fallback bounding box from the earlier automated HSV annotation pass. Per the strict protocol, the pipeline stops here and reports:

```
TRAINING BLOCKED — DATASET STILL CONTAINS FALLBACK ANNOTATIONS
```

No new dataset (`dataset/yolo_3class_new/`) was created. No model was trained. No production file was touched.

---

## 2. Dataset Locations (verified on disk)

| Item | Path |
|---|---|
| Working images (source) | `dataset/mpbd18_working/{Bel,Ashwagandha,Tulshi}/` |
| Working labels (source) | `dataset/mpbd18_working/labels/{Bel,Ashwagandha,Tulshi}/` |
| Annotated YOLO dataset (split) | `dataset/yolo_mpbd18/images/{train,val,test}/` |
| Split labels | `dataset/yolo_mpbd18/labels/{train,val,test}/` |
| Config YAML | `dataset/yolo_mpbd18/data.yaml` |
| Annotation manifest | `dataset/mpbd18_working/annotations_metadata.json` |

---

## 3. Image / Label Integrity (Step 1 checks)

| Check | Train | Val | Test | Result |
|---|---:|---:|---:|---|
| Images | 420 | 120 | 60 | ✅ |
| Label files | 420 | 120 | 60 | ✅ |
| Missing labels | 0 | 0 | 0 | ✅ |
| Orphan labels | 0 | 0 | 0 | ✅ |
| Empty labels | 0 | 0 | 0 | ✅ |
| Malformed / non-numeric lines | 0 | 0 | 0 | ✅ |
| Out-of-range coordinates | 0 | 0 | 0 | ✅ |
| Zero-size boxes | 0 | 0 | 0 | ✅ |

All 600 label files are **syntactically valid YOLO** (`class x_c y_c w h`). This is necessary but not sufficient.

---

## 4. CRITICAL — Fallback Box Contamination (gate failed)

The exact repeated fallback box `(0.497768, 0.497768, 0.897321, 0.897321)` (the "central ~90% region" fallback from `scratch/annotate_mpbd18.py`) was counted directly from the current label files:

| Split | Label lines | Exact fallback boxes | Affected % |
|---|---:|---:|---:|
| Train | 420 | **362** | 86.2% |
| Val | 120 | **98** | 81.7% |
| Test | 60 | **54** | 90.0% |
| **Total** | **600** | **514** | **85.7%** |

Per class (all splits combined):

| Class | Images | Estimated fallback share |
|---|---:|---:|
| Bel | 200 | ~60.5% (121) |
| Ashwagandha | 200 | ~99.5% (199) |
| Tulshi | 200 | ~97.0% (194) |
| **Total** | **600** | ~85.7% (514) |
---

## 5. Data Leakage (read-only result)

- Exact MD5 hash overlap train↔val / train↔test / val↔test = **0**
- Perceptual aHash cross-split collisions = **0**
- Duplicate hashes within a split = **0**

Leakage check: **CLEAN** (no leakage). Splits are grouped by capture-sequence families, which is correct.

---

## 6. Image Resolution (source of truth)

Manifest and on-disk inspection confirm the MPBD-18 working subset images are **224×224 px** (JPEG), *not* 640×640 as one older doc claims. Future training must use `imgsz` tuned to this (e.g. 224–320). Noted for later; irrelevant while blocked.

---

## 7. Hardware / CUDA Environment

Checked on the host (`d:\AYUVerify\backend\.venv`):

```
torch: 2.13.0+cpu
cuda_available: False
device_count: 0
ultralytics: 8.4.117
```

**No GPU is available on this host.** Even with clean labels, training would require the separate NVIDIA RTX 2050 machine described in `docs/ML_SETUP.md`.

---

## 8. Why Training Is Blocked (Gate evaluation)

| Condition (from Step 2) | Result |
|---|---|
| 1. Labels valid YOLO format | ✅ |
| 2. No significant fallback-box contamination | ❌ 85.7% exact repeated box |
| 3. Boxes correspond to actual plant location | ❌ (fallback box ≠ tight object box) |
| 4. No leakage | ✅ |
| 5. All classes contain usable annotations | ❌ (~99.5% / 97% / 60.5% contamination) |
| 6. Class distribution reasonable | ✅ 200/200/200 balanced |

Because **conditions 2, 3 and 5 fail**, the gate stops before dataset creation and before training.

---

## 9. What Must Be Fixed Before Training (later, by a future task)

1. **Re-annotate the MPBD-18 subset with real, tight object bounding boxes** (human labeler / supervised label tool), or **retain only the 86 `VALID_AUTO` segmentation boxes and discard/redo the 514 fallback `VALID_REFINED` boxes**.
2. Re-run a **fallback-box scanner**; require **0%** contamination and a human spot-check of ≥20% / class.
3. Keep the identical 70/20/10 split; re-verify leakage = 0.
4. Once clean: build the separate training copy `dataset/yolo_3class_new/` with class order `0=Bel, 1=Ashwagandha, 2=Tulshi`, train on a GPU machine with `imgsz≈224–320`, then validate.

---

## 10. Production / Existing Assets — Integrity Confirmed

| Asset | Status |
|---|---|
| `runs/ayurverify_class01_exp2/weights/best.pt` | ✅ exists, 6,242,858 B, mtime 2026-08-12; SHA256 `23AFD90E…B876F` (captured, untouched) |
| `dataset/yolo/` (2-class Aloevera+Amla) | ✅ untouched (only read) |
| `runs/mpbd18_smoke_test` | ✅ untouched (only read) |
| Backend / frontend / MongoDB / supply-chain | ✅ untouched (no code, no DB access) |
| `dataset/mpbd18_working/`, `dataset/yolo_mpbd18/` | ✅ untouched (only read) |

Only new file: this report (`docs/THREE_CLASS_TRAINING_BLOCKED_REPORT.md`).

---

## 11. Final Verdict

| Item | Value |
|---|---|
| NEW 3-CLASS MODEL TRAINING STATUS | **BLOCKED** |
| NEW MODEL PATH | n/a (no model trained) |
| EXISTING ALOEVERA + AMLA MODEL | **UNCHANGED** |
| PRODUCTION AYUVERIFY | **UNCHANGED** |
| Reason | Dataset still contains 514/600 (85.7%) exact fallback annotations |

---

*Generated by read-only verification. No training, no dataset creation, no annotation edits, no model or production changes were performed.*