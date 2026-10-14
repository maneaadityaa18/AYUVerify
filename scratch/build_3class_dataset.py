# Build separate 3-class YOLOv8 dataset. Read-only on SOURCES; writes only to dataset/yolo_3class_training/
# Class order: 0=Bel 1=Ashwagandha 2=Tulshi. Old->new remap: 2->0, 0->1, 1->2.
import os, sys, shutil, json

ROOT = r"d:\AYUVerify"
YOLO = os.path.join(ROOT, "dataset", "yolo_mpbd18")
OUT  = os.path.join(ROOT, "dataset", "yolo_3class_training")
SPLITS = ["train", "val", "test"]
FALLBACK = (0.497768, 0.497768, 0.897321, 0.897321)
OLD2NEW = {2: 0, 0: 1, 1: 2}
PREFIX_CLS = {"bel": "Bel", "ashwagandha": "Ashwagandha", "tulshi": "Tulshi"}
NEW_ID = {"bel": 0, "ashwagandha": 1, "tulshi": 2}

def load_meta():
    meta = {}
    p = os.path.join(ROOT, "dataset", "mpbd18_working", "annotations_metadata.json")
    if not os.path.exists(p):
        return meta
    with open(p, "r", encoding="utf-8") as f:
        for r in json.load(f):
            b = os.path.basename(r.get("image_path", ""))
            if b:
                meta[b] = r
    return meta
def seg_bbox(img_path, prefix):
    try:
        import cv2
        import numpy as np
    except Exception:
        return None
    img = cv2.imread(img_path)
    if img is None:
        return None
    h, w = img.shape[:2]
    img_area = float(w * h)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    if prefix == "tulshi":
        low, high = np.array([25, 30, 25], np.uint8), np.array([85, 255, 255], np.uint8)
    elif prefix == "ashwagandha":
        low, high = np.array([20, 25, 25], np.uint8), np.array([90, 255, 255], np.uint8)
    else:
        low, high = np.array([20, 25, 20], np.uint8), np.array([95, 255, 255], np.uint8)
    mask = cv2.inRange(hsv, low, high)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
    mask = cv2.morphologyEx(cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k), cv2.MORPH_OPEN, k)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    min_area = img_area * 0.010
    sig = [c for c in contours if cv2.contourArea(c) >= min_area]
    if not sig:
        return None
    sig = sorted(sig, key=cv2.contourArea, reverse=True)[:5]
    xs, ys = [], []
    for c in sig:
        x, y, bw, bh = cv2.boundingRect(c)
        xs += [x, x + bw]; ys += [y, y + bh]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    bw, bh = x1 - x0, y1 - y0
    if bw >= 0.92 * w and bh >= 0.92 * h:
        return None
    pad_w = int(bw * 0.03); pad_h = int(bh * 0.03)
    x = max(0, x0 - pad_w); y = max(0, y0 - pad_h)
    nw = min(w - x, bw + 2 * pad_w); nh = min(h - y, bh + 2 * pad_h)
    if nw < 4 or nh < 4:
        return None
    return (round((x + nw / 2.0) / w, 6), round((y + nh / 2.0) / h, 6),
            round(nw / w, 6), round(nh / h, 6))
def is_fallback(b):
    return b and abs(b[0] - 0.497768) < 1e-4 and abs(b[1] - 0.497768) < 1e-4 \
       and abs(b[2] - 0.897321) < 1e-4 and abs(b[3] - 0.897321) < 1e-4

def main():
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    for sub in ["images/train","images/val","images/test","labels/train","labels/val","labels/test"]:
        os.makedirs(os.path.join(OUT, sub), exist_ok=True)
    meta = load_meta()
    accepted = {s: {c: 0 for c in PREFIX_CLS.values()} for s in SPLITS}
    excluded = []; issues = []
    for s in SPLITS:
        idir = os.path.join(YOLO, "images", s)
        ldir = os.path.join(YOLO, "labels", s)
        for fname in sorted(os.listdir(idir)):
            if not fname.lower().endswith((".jpg", ".jpeg", ".png")):
                continue
            base = os.path.splitext(fname)[0]
            prefix = base.split("_")[0].lower()
            if prefix not in PREFIX_CLS:
                issues.append((s, fname, "unknown prefix")); continue
            cls_name = PREFIX_CLS[prefix]
            lblf = os.path.join(ldir, base + ".txt")
            if not os.path.exists(lblf):
                excluded.append((s, fname, "missing label")); continue
            with open(lblf, "r", encoding="utf-8") as f:
                lines = [x.strip() for x in f if x.strip()]
            if len(lines) != 1:
                excluded.append((s, fname, f"lines={len(lines)}")); continue
            parts = lines[0].split()
            if len(parts) != 5:
                excluded.append((s, fname, "malformed")); continue
            try:
                old_id = int(parts[0])
            except ValueError:
                excluded.append((s, fname, "non-numeric")); continue
            new_id = OLD2NEW.get(old_id, NEW_ID[prefix])
            box = None
            rec = meta.get(fname)
            if rec and rec.get("status") == "VALID_AUTO" and rec.get("yolo_bbox"):
                bb = tuple(rec["yolo_bbox"])
                if not is_fallback(bb):
                    box = bb
            if box is None:
                srcimg = os.path.join(idir, fname)
                box = seg_bbox(srcimg, prefix)
            if box is None or is_fallback(box):
                excluded.append((s, fname, "no reliable bbox")); continue
            if not (0.0 <= box[0] <= 1.0 and 0.0 <= box[1] <= 1.0 and 0.0 < box[2] <= 1.0 and 0.0 < box[3] <= 1.0):
                excluded.append((s, fname, "out-of-range")); continue
            shutil.copy2(os.path.join(idir, fname), os.path.join(OUT, "images", s, fname))
            with open(os.path.join(OUT, "labels", s, base + ".txt"), "w", encoding="utf-8") as fh:
                fh.write(f"{new_id} {box[0]} {box[1]} {box[2]} {box[3]}\n")
            accepted[s][cls_name] += 1
    print("=== BUILD SUMMARY ===")
    total = 0
    for s in SPLITS:
        row = accepted[s]
        t = sum(row.values()); total += t
        print(s, dict(row), "total", t)
    print("EXCLUDED", len(excluded), "| ISSUES", len(issues))
    for e in excluded[:80]:
        print("  excl:", e)
    print("TOTAL ACCEPTED", total)
    yaml = ("path: dataset/yolo_3class_training\ntrain: images/train\nval: images/val\n"
            "test: images/test\n\nnames:\n  0: Bel\n  1: Ashwagandha\n  2: Tulshi\n")
    with open(os.path.join(OUT, "data.yaml"), "w", encoding="utf-8") as f:
        f.write(yaml)
    with open(os.path.join(OUT, "build_issues.json"), "w", encoding="utf-8") as f:
        json.dump({"excluded": excluded[:300], "issues_count": len(issues)}, f, indent=2)
    print("data.yaml + build_issues.json written to", OUT)

if __name__ == "__main__":
    main()