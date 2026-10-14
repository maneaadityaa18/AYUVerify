# AyurVerify — 3-Class (Bel / Ashwagandha / Tulshi) Training Gate Report (FINAL)

**Status:** 🛑 BLOCKED — QUALITY GATE FAILED, NO TRAINING PERFORMED
**Date:** 2026-08-21
**Device:** Current host only (CPU). No CUDA available (`torch 2.13.0+cpu`).
**Rules honored:** separate dataset only; production model, `dataset/yolo/`, backend, frontend, MongoDB, and supply-chain left untouched.

---

## 1. Executive Summary

The task was to train a new 3-class YOLOv8n model:
`0=Bel, 1=Ashwagandha, 2=Tulshi` on this device only, while protecting the
production 2-class model (`runs/ayurverify_class01_exp2/weights/best.pt`).

During dataset preparation, the mandatory **annotation-quality gate failed** for a
3-class model. After stripping the known fallback annotations
(`0 0.497768 0.497768 0.897321 0.897321` = 514/600 in the source set), the number
of genuinely usable (tight, mask-derived) boxes per class is **Bel: 87,
Ashwagandha: 1, Tulshi: 7** for train/val/test *combined*.

This yields per-split usable images of:

| Split | Bel | Ashwagandha | Tulshi |
|---|---|---|---|
| train | 60 | **1** | 5 |
| val | 20 | **0** | 2 |
| test | 7 | **0** | **0** |

A class with **1 training image and 0 validation/0 test images** cannot be
meaningfully trained, and test coverage is absent for Tulshi. Per the task
specification:

> *"If the dataset is not reliable enough for training: STOP. Do NOT train
> just to produce a model."* — and pre-condition (Annotation problem) —
> "Do NOT blindly train on the existing labels… Do NOT fabricate
> annotations."

Therefore **no training was run**. This report documents what was verified,
what was created, and exactly what must change before a real 3-class model can
be trained.

---

## 2. Production Model Integrity (before → after)

| Check | Value | Status |
|---|---|---|
| Path | `runs/ayurverify_class01_exp2/weights/best.pt` | — |
| Size before | 6,242,858 bytes | ✅ |
| Size after | 6,242,858 bytes | ✅ UNCHANGED |
| SHA256 before | `23AFD90E…B876F` | ✅ |
| SHA256 after | `23AFD90E…B876F` | ✅ UNCHANGED |

`dataset/yolo/` (2-class Aloevera+Amla): **UNCHANGED** (read-only).
Backend / frontend / MongoDB / supply chain: **UNCHANGED**.
`dataset/yolo_mpbd18/` and `dataset/mpbd18_working/`: **UNCHANGED** (read-only).

---

## 3. Hardware / Environment (this device only)

```
torch:         2.13.0+cpu
cuda_available: False
device_count:   0
ultralytics:   8.4.117
```

CUDA is **not** available → the gate would require CPU training. That alone is not
a blocker, but combined with the dataset problem it is: even a CPU run would
produce a meaningless 3-class model with 1 Ash image.

---

## 4. Dataset Preparation (new, separate dir only)

Created (fresh, no change to any existing dataset):

```
dataset/yolo_3class_training/
├── images/{train,val,test}/   (Bel, Ashwagandha, Tulshi copies)
├── labels/{train,val,test}/   (YOLO .txt, retitled to new ids)
└── data.yaml                  (0=Bel, 1=Ashwagandha, 2=Tulshi)
```

- **Class ID remap applied inside the new set only:** old `2→0` (Bel),
  old `0→1` (Ash), old `1→2` (Tulshi).
- **Annotation filter:** source boxes equal to the known fallback
  `0 0.497768 0.497768 0.897321 0.897321`, or those for which a fresh HSV mask
  could not produce a real object box, were **excluded** from the new copy and
  logged in `dataset/yolo_3class_training/build_issues.json`.
- **No fabrication.** I did not inject guessed boxes.

---

## 5. New Dataset Quality Gate Results

### Checks on the new 3-class set

| Check | Result |
|---|---|
| Images in train/val/test | 66 / 22 / 7 (total 95) |
| Labels | 66 / 22 / 7 — all present |
| Missing / orphan labels | 0 / 0 |
| Empty labels | 0 |
| Malformed lines | 0 |
| Invalid coordinates (range) | 0 |
| Zero-size boxes | 0 |
| **Fallback box contamination** | **0** ✅ |
| Cross-split duplicate-image leakage (MD5) | **0** ✅ |
| Class distribution | ❌ severely imbalanced (1 Ash; 0 Ash val/test; 0 Tul test) |

### Per-class usable annotation supply

| Class | VALID_AUTO in source | Usable boxes used | Split coverage |
|---|---|---|---|
| Bel | 79 | 87 | 🟢 60/20/7 |
| Ashwagandha | 1 | 1 | 🔴 1/0/0 |
| Tulshi | 6 | 7 | 🟠 5/2/0 |

The `VALID_AUTO` counts come from `dataset/mpbd18_working/annotations_metadata.json`.
The ~514 remaining source labels are nearly-identical fallback boxes of no
localization value.

### Verdict

```
3-CLASS DATASET QUALITY GATE: BLOCKED
Bel:          usable annotations exist  (60/20/7)
Ashwagandha:  NOT usable — 1 train, 0 val, 0 test
Tulshi:       NOT usable — 5 train, 2 val, 0 test
Class distribution: invalid for 3-class training
Dataset status: BLOCKED  (do NOT train)
```

---

## 6. Why Training Was Not Run

1. **Ashwagandha** cannot fan out to val/test; model would overfit-and-nothing;
   no val/test metrics are possible.
2. **Tulshi** test set is empty → no honest test metrics.
3. The task explicitly forbids training a model "just to produce a model" when
   data is not reliable.
4. No fabrication is permitted — filling val/test with placeholder boxes would
   violate the task's hard rule.

**No training was started; no weights directory was written.**

---

## 7. Recommended Fix (for a real future attempt)

The root cause is not the code — it's that the MPBD-18 3-class source with HSV
auto-labels offers real boxes for only ~15% of images (86/600). To train a
meaningful 3-class YOLO on this device:

1. Obtain **human-verified bounding boxes** (labelImg/CVAT) for the Bel /
   Ashwagandha / Tulshi images (at least several Ashwagandha + Tulshi per split).
2. Re-run this build step (fresh external dir) with those verified boxes, then
   re-run the same whole gate.
3. Only then run CPU training (imgsz ~224–320, batch 4–8, epochs ~50,
   patience 15) in a **new runs/…3class… path**.

---

## 8. Files Created / Verified

| File | Content |
|---|---|
| `dataset/yolo_3class_training/` | new 3-class YOLO dataset (95 usable images + labels + data.yaml) |
| `dataset/yolo_3class_training/build_issues.json` | excluded-list & issues |
| `scratch/build_3class_dataset.py` | reproducible build script |
| `scratch/diag_seg.py` | mask-coverage diagnostic |
| `docs/THREE_CLASS_TRAINING_FINAL_REPORT.md` | this report |

No existing dataset, model, backend, frontend, or DB file was modified.
`runs/ayurverify_class01_exp2/weights/best.pt` size/SHA256 unchanged.

---

## 9. Final Status

```
NEW 3-CLASS MODEL TRAINING STATUS: BLOCKED (dataset quality gate failed)
NEW MODEL PATH: n/a (no weights trained)
EXISTING ALOEVERA + AMLA MODEL: UNCHANGED
PRODUCTION AYUVERIFY: UNCHANGED
```
