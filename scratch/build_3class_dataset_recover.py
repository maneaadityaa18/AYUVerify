# Build dataset/yolo_3class_training with genuine image-derived boxes only.
# Per image: keep valid non-fallback source box (remap id); else attempt HSV &
# edge-density object recovery from image pixels; else discard image.
# No fabrication, no cross-image copying.
import os, sys, shutil, json, collections, hashlib
import cv2
import numpy as np

ROOT = r"d:\AYUVerify"
YOLO = os.path.join(ROOT, "dataset", "yolo_mpbd18")
META = os.path.join(ROOT, "dataset", "mpbd18_working", "annotations_metadata.json")
OUT = os.path.join(ROOT, "dataset", "yolo_3class_training")
SPLITS = ["train", "val", "test"]
FBK = (0.497768, 0.497768, 0.897321, 0.897321)
OLD2NEW = {2: 0, 0: 1, 1: 2}
PREFIX_CLS = {"bel": "Bel", "ashwagandha": "Ashwagandha", "tulshi": "Tulshi"}
NEW_ID = {"bel": 0, "ashwagandha": 1, "tulshi": 2}

def is_fbk(b):
    if b is None:
        return False
    return abs(b[0]-0.497768) < 1e-4 and abs(b[1]-0.497768) < 1e-4 \
        and abs(b[2]-0.897321) < 1e-4 and abs(b[3]-0.897321) < 1e-4

def norm_box(x, y, w, h, W, H):
    if w < 6 or h < 6:
        return None
    x0 = max(0, x); y0 = max(0, y)
    x1 = min(W, x + w); y1 = min(H, y + h)
    if x1 - x0 < 6 or y1 - y0 < 6:
        return None
    xc = (x0 + (x1 - x0) / 2.0) / W
    yc = (y0 + (y1 - y0) / 2.0) / H
    nw = (x1 - x0) / W; nh = (y1 - y0) / H
    if not (0.0 <= xc <= 1.0 and 0.0 <= yc <= 1.0 and 0.0 < nw <= 1.0 and 0.0 < nh <= 1.0):
        return None
    return (round(xc, 6), round(yc, 6), round(nw, 6), round(nh, 6))
def recover_box(img_path, prefix):
    """Return normalized box recovered from image pixels, or None."""
    img = cv2.imread(img_path)
    if img is None:
        return None
    H, W = img.shape[:2]
    best = None
    best_area = None

    # Attempt A: class-tuned HSV green segmentation
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    if prefix == "tulshi":
        low = np.array([25, 30, 25], np.uint8); high = np.array([85, 255, 255], np.uint8)
    elif prefix == "ashwagandha":
        low = np.array([20, 25, 25], np.uint8); high = np.array([95, 255, 255], np.uint8)
    else:
        low = np.array([20, 25, 20], np.uint8); high = np.array([100, 255, 255], np.uint8)
    mask = cv2.inRange(hsv, low, high)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, k)
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    sig = [c for c in cnts if cv2.contourArea(c) >= 0.01 * W * H]
    if sig:
        sig = sorted(sig, key=cv2.contourArea, reverse=True)[:5]
        xs = []; ys = []
        for c in sig:
            x, y, w, h = cv2.boundingRect(c)
            xs += [x, x + w]; ys += [y, y + h]
        bx, by = min(xs), min(ys)
        bw, bh = max(xs) - bx, max(ys) - by
        if not (bw >= 0.92 * W and bh >= 0.92 * H):
            padw = int(bw * 0.03); padh = int(bh * 0.03)
            bx = max(0, bx - padw); by = max(0, by - padh)
            bw = min(W - bx, bw + 2 * padw); bh = min(H - by, bh + 2 * padh)
            b = norm_box(bx, by, bw, bh, W, H)
            if b and b[2] * b[3] <= 0.92 * 0.92:
                best = b; best_area = b[2] * b[3]

    # Attempt B: edge-density object segmentation (color-independent)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blur, 50, 150)
    ek = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    emask = cv2.morphologyEx(cv2.dilate(edges, ek), cv2.MORPH_CLOSE, ek)
    ecnts, _ = cv2.findContours(emask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    esig = [c for c in ecnts if cv2.contourArea(c) >= 0.03 * W * H]
    if esig:
        esig = sorted(esig, key=cv2.contourArea, reverse=True)[:5]
        xs = []; ys = []
        for c in esig:
            x, y, w, h = cv2.boundingRect(c)
            xs += [x, x + w]; ys += [y, y + h]
        bx, by = min(xs), min(ys)
        bw, bh = max(xs) - bx, max(ys) - by
        if not (bw >= 0.93 * W and bh >= 0.93 * H):
            b = norm_box(bx, by, bw, bh, W, H)
            if b and b[2] * b[3] > (best_area if best_area is not None else 0.0):
                best = b; best_area = b[2] * b[3]
    return best
def main():
    meta = json.load(open(META, encoding="utf-8"))
    meta_by = {}
    for r in meta:
        b = os.path.basename(r.get("image_path", ""))
        if b:
            meta_by[b] = r

    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    for sub in ["images/train","images/val","images/test","labels/train","labels/val","labels/test"]:
        os.makedirs(os.path.join(OUT, sub), exist_ok=True)

    counts = {s: {c: 0 for c in PREFIX_CLS.values()} for s in SPLITS}
    kept_src = 0; recovered = 0; discarded = []
    for s in SPLITS:
        idir = os.path.join(YOLO, "images", s)
        ldir = os.path.join(YOLO, "labels", s)
        for fname in sorted(os.listdir(idir)):
            if not fname.lower().endswith((".jpg", ".jpeg", ".png")):
                continue
            base = os.path.splitext(fname)[0]
            prefix = base.split("_")[0].lower()
            if prefix not in PREFIX_CLS:
                continue
            cls = PREFIX_CLS[prefix]
            src_lbl = os.path.join(ldir, base + ".txt")
            box = None; src_used = False; old_id = None
            if os.path.exists(src_lbl):
                with open(src_lbl, encoding="utf-8") as f:
                    lines = [x.strip() for x in f if x.strip()]
                if len(lines) == 1:
                    p = lines[0].split()
                    if len(p) == 5:
                        try:
                            old_id = int(p[0]); xc = float(p[1]); yc = float(p[2]); w = float(p[3]); h = float(p[4])
                        except ValueError:
                            old_id = None
                        if is_fbk((xc, yc, w, h)):
                            box = None
                        elif (0 <= xc <= 1 and 0 <= yc <= 1 and 0 < w <= 1 and 0 < h <= 1):
                            box = (round(xc,6), round(yc,6), round(w,6), round(h,6)); src_used = True
            if box is None:
                box = recover_box(os.path.join(idir, fname), prefix)
                if box is not None:
                    recovered += 1
            else:
                kept_src += 1
            if box is None or is_fbk(box):
                discarded.append((s, fname))
                continue
            if src_used and old_id is not None:
                new_id = OLD2NEW.get(old_id, NEW_ID[prefix])
            else:
                new_id = NEW_ID[prefix]
            shutil.copy2(os.path.join(idir, fname), os.path.join(OUT, "images", s, fname))
            with open(os.path.join(OUT, "labels", s, base + ".txt"), "w", encoding="utf-8") as fh:
                fh.write("%d %s\n" % (new_id, " ".join(str(v) for v in box)))
            counts[s][cls] += 1

    print("=== RECOVERY BUILD SUMMARY ===")
    total = 0
    for s in SPLITS:
        row = counts[s]
        t = sum(row.values()); total += t
        print(s, dict(row), "total", t)
    print("kept source annotations:", kept_src)
    print("recovered from image pixels:", recovered)
    print("discarded images:", len(discarded))
    for e in discarded[:60]:
        print("  discard:", e)
    print("TOTAL IMAGES IN NEW SET:", total)

    yaml = ("path: dataset/yolo_3class_training\ntrain: images/train\nval: images/val\n"
            "test: images/test\n\nnames:\n  0: Bel\n  1: Ashwagandha\n  2: Tulshi\n")
    with open(os.path.join(OUT, "data.yaml"), "w", encoding="utf-8") as f:
        f.write(yaml)
    with open(os.path.join(OUT, "build_report.json"), "w", encoding="utf-8") as f:
        json.dump({"counts": counts, "discarded": discarded, "src_kept": kept_src, "recovered": recovered}, f, indent=2)
    print("data.yaml + build_report.json written.")

if __name__ == "__main__":
    main()