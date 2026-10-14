# Read-only diagnostic: how does seg_bbox behave on every split image?
import os, sys, collections, statistics

PREFIX_CLS = {"bel": "Bel", "ashwagandha": "Ashwagandha", "tulshi": "Tulshi"}
YOLO = r"d:\AYUVerify\dataset\yolo_mpbd18"
SPLITS = ["train", "val", "test"]

sys.path.insert(0, r"d:\AYUVerify\scratch")
import build_3class_dataset as B

covbycls = collections.defaultdict(list)

for s in SPLITS:
    idir = os.path.join(YOLO, "images", s)
    for fname in sorted(os.listdir(idir)):
        if not fname.lower().endswith(".jpg"):
            continue
        prefix = os.path.splitext(fname)[0].split("_")[0].lower()
        if prefix not in PREFIX_CLS:
            continue
        cls = PREFIX_CLS[prefix]
        box = B.seg_bbox(os.path.join(idir, fname), prefix)
        if box is not None:
            _, _, w, h = box
            covbycls[cls].append(w * h)

print("=== seg_bbox: boxes produced per class ===")
for c in ("Bel", "Ashwagandha", "Tulshi"):
    print(" ", c, "has", len(covbycls[c]), "boxes")

print("=== coverage (w*h) stats for produced boxes per class ===")
for cls in ("Bel", "Ashwagandha", "Tulshi"):
    vals = covbycls[cls]
    if not vals:
        print(" ", cls, "no boxes")
        continue
    print(" ", cls, "n=", len(vals),
          "min=%.3f med=%.3f max=%.3f" % (min(vals), statistics.median(vals), max(vals)))
    print("     coverage >=0.6:", sum(1 for v in vals if v >= 0.6),
          ">=0.8:", sum(1 for v in vals if v >= 0.8),
          "<0.10:", sum(1 for v in vals if v < 0.10))