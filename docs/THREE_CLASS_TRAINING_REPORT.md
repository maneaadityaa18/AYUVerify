# AYUVerify — 3-Class Training Report

**Verdict: 🛑 BLOCKED — DATASET DOES NOT CONTAIN ENOUGH VERIFIED ANNOTATIONS**
**Date:** 2026-08-21 | **Device:** Current host only (CPU)

---

## 1. Hardware

| Item | Value |
|---|---|
| Python | 3.13.5 |
| PyTorch | 2.13.0+cpu |
| CUDA available | **False** |
| GPU count | 0 |
| CPU | Intel Core i3-1115G4 @ 3.00 GHz (2 cores / 4 threads) |
| RAM | 7.65 GB |
| Device used | CPU (this device only — no switch, no cloud, no install) |

---

## 2. Dataset

- Source images: `dataset/mpbd18_working/{Bel,Ashwagandha,Tulshi}/` (200 each)
- Annotated source: `dataset/yolo_mpbd18/` (train 420 / val 120 / test 60)
- Source config: `dataset/yolo_mpbd18/data.yaml` (0=Ashwagandha, 1=Tulshi, 2=Bel)
- New isolated workspace: `dataset/yolo_3class_training/`
  - `images/{train,val,test}/`, `labels/{train,val,test}/`, `data.yaml`
  - `data.yaml` uses exactly: `0=Bel, 1=Ashwagandha, 2=Tulshi`
  - Class remap applied **only** inside the new copy (source 2→0, 0→1, 1→2); original labels untouched.
- Image resolution (verified from actual files): **224×224 px** (JPEG).

---

## 3. Annotation Quality

Fresh scan of the current `dataset/yolo_mpbd18/` labels:

| Split | Lines | Exact fallback box `0 0.497768 0.497768 0.897321 0.897321` | % |
|---|---:|---:|---:|
| train | 420 | 362 | 86.2% |
| val | 120 | 98 | 81.7% |
| test | 60 | 54 | 90.0% |
| **Total** | **600** | **514** | **85.7%** |

Genuine usable (non-fallback) boxes available in the entire source, from `annotations_metadata.json`:

| Class | VALID_AUTO (genuine, tight) labels | Note |
|---|---|---:|---|
| Bel | 79 | ✅ real boxes exist |
| Ashwagandha | 1 | ❌ essentially none |
| Tulshi | 6 | ❌ too few |
| **Total genuine** | **86 / 600** | 86 usable among source annotations |

Malformed labels: **0**. Missing labels: **0**. Orphan labels: **0**. Missing/empty: **0**.

---

## 4. Class Distribution (isolated 3-class training set — current real counts)

| Class | Train | Val | Test |
|---|---:|---:|---:|
| Bel | 60 | 20 | 7 |
| Ashwagandha | **1** | **0** | **0** |
| Tulshi | 5 | 2 | **0** |
| **Total** | 66 | 22 | 7 = **95 usable images** |

Fallback-box contamination in new set: **0** ✅

---

## 5. Leakage Check

- Cross-split MD5 hash overlap (train↔val, train↔test, val↔test): **0**
- Unique images: **95 / 95** → **no leakage** ✅

---

## 6. Training Configuration

**Not executed.** The mandatory gate was not met, so **no training run was started.**
Documented planned config for a future run (on this CPU device): `yolov8n`, `imgsz≈224–320`,
batch 4–8, epochs ~50, patience 15, device `cpu`, run dir `runs/ayurverify_3class/` (new only).

---

## 7. Training / Test / Per-Class Metrics

**N/A — training blocked.** No model produced, no metrics, no confusion matrix.

---

## 8. Model Location

None created. Path intended for the future run: `runs/ayurverify_3class/weights/best.pt` (does not exist yet). `runs/ayurverify_class01_exp2/` was never touched.

---

## 9. Existing Production Model Integrity

| Check | Value | Status |
|---|---|---|
| Path | `runs/ayurverify_class01_exp2/weights/best.pt` | — |
| SHA256 before | `23AFD90E457BE86C58AAB36B5DF73F9CC15CF6A7842BBE62A8AE164D824B876F` | ✅ |
| SHA256 after | `23AFD90E457BE86C58AAB36B5DF73F9CC15CF6A7842BBE62A8AE164D824B876F` | ✅ Identical |
| File size before / after | 6,242,858 / 6,242,858 | ✅ Identical |
| `dataset/yolo/` (2-class) | read-only | ✅ Unchanged |
| Backend / frontend / MongoDB / supply chain | read-only | ✅ Unchanged |

---

## 10. Git Status

All entries are **new (untracked)** files created during these audit/prep experiments;
**no existing tracked file was modified**:

```
?? dataset/yolo_3class_training/
?? docs/THREE_CLASS_TRAINING_BLOCKED_REPORT.md
?? docs/THREE_CLASS_TRAINING_FINAL_REPORT.md
?? scratch/build_3class_dataset.py
?? scratch/diag_seg.py
?? scratch/verify_gate_3class.py
```

Result: **No production modification** (2-class model + dataset byte-identical).

---

## 11. Final Verdict

```
3-CLASS TRAINING BLOCKED

Reason:
INSUFFICIENT VERIFIED ANNOTATIONS

Per-class verified gaps (current source data):
  Bel:         60 / 20 / 7   (train/val/test) ✅ usable
  Ashwagandha:  1 / 0 / 0    ❌ 0 val + 0 test (and only 1 train)
  Tulshi:       5 / 2 / 0    ❌ 0 test

What is missing before training can safely proceed:
  1. Verified (human-supervised or otherwise trusted) bounding boxes for
     Ashwagandha — at least a few dozen across train/val/test.
  2. Verified Tulshi boxes for the TEST split (0 currently).
  3. Ideally ≥20-50 usable boxes per class per split to make a fair 3-class model.

No fallback boxes were used. No leakage exists. No fake data was generated.
The 3-class dataset stays isolated from production.
```

---

*End of report. Generated on this device; no GPU, no remote machine, no production changes.*