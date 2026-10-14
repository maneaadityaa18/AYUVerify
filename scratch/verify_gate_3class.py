# Read-only 3-class training gate verification.
import os, json, collections, glob

Y = r"d:/AYUVerify/dataset/yolo_mpbd18/labels"
FBK = (0.497768, 0.497768, 0.897321, 0.897321)

def is_fbk(xc, yc, w, h):
    return abs(xc-0.497768) < 1e-4 and abs(yc-0.497768) < 1e-4 \
        and abs(w-0.897321) < 1e-4 and abs(h-0.897321) < 1e-4

print("=== SOURCE yolo_mpbd18 label scan (fallback contamination) ===")
for s in ["train", "val", "test"]:
    base = os.path.join(Y, s)
    files = glob.glob(os.path.join(base, "*.txt"))
    total = 0; fbk = 0
    cls = collections.Counter()
    for f in files:
        with open(f, encoding="utf-8") as fh:
            lines = [x.strip() for x in fh if x.strip()]
        total += len(lines)
        for ln in lines:
            p = ln.split()
            if len(p) != 5:
                continue
            cid = int(p[0]); xc = float(p[1]); yc = float(p[2]); w = float(p[3]); h = float(p[4])
            cls[cid] += 1
            if is_fbk(xc, yc, w, h):
                fbk += 1
    pct = (100.0 * fbk / total) if total else 0.0
    print(" %s: files=%d lines=%d fallback=%d (%.1f%%) class_ids=%s" % (s, len(files), total, fbk, pct, dict(cls)))

print("=== SOURCE metadata status per class ===")
p = r"d:/AYUVerify/dataset/mpbd18_working/annotations_metadata.json"
recs = json.load(open(p, encoding="utf-8"))
st = collections.Counter((r["class_name"], r["status"]) for r in recs)
va = {}
for c in ("Bel", "Ashwagandha", "Tulshi"):
    auto = sum(1 for r in recs if r["class_name"] == c and r["status"] == "VALID_AUTO")
    va[c] = auto
    print(" %s VALID_AUTO=%d (usable genuine boxes)" % (c, auto))

print("=== NEW dataset dataset/yolo_3class_training current state ===")
OUT = r"d:/AYUVerify/dataset/yolo_3class_training"
if os.path.isdir(OUT):
    for s in ["train", "val", "test"]:
        idir = os.path.join(OUT, "images", s); ldir = os.path.join(OUT, "labels", s)
        imgs = [f for f in os.listdir(idir) if f.lower().endswith((".jpg", ".jpeg", ".png"))]
        per = collections.Counter()
        fbk = 0
        for f in os.listdir(ldir):
            if not f.endswith(".txt"):
                continue
            pre = f.split("_")[0].lower()
            with open(os.path.join(ldir, f), encoding="utf-8") as fh:
                for ln in fh:
                    p = ln.split()
                    if len(p) == 5:
                        cid = int(p[0]); per[cid] += 1
                        if is_fbk(float(p[1]), float(p[2]), float(p[3]), float(p[4])):
                            fbk += 1
        name = {0: "Bel", 1: "Ashwagandha", 2: "Tulshi"}
        per_named = {name[k]: v for k, v in per.items()}
        print(" %s: images=%d fallback=%d per_class=%s" % (s, len(imgs), fbk, per_named))
else:
    print(" dataset/yolo_3class_training NOT PRESENT")