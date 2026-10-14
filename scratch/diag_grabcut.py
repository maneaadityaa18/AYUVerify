# Test: GrabCut per-image foreground box recovery on a sample.
import os, collections, random
import cv2
import numpy as np
from build_3class_dataset_recover import PREFIX_CLS
YOLO = r"d:\AYUVerify\dataset\yolo_mpbd18"

def grabcut_box(p):
    img = cv2.imread(p)
    if img is None:
        return None
    H, W = img.shape[:2]
    mask = np.zeros((H, W), np.uint8)
    rect = (int(W*0.05), int(H*0.05), int(W*0.90), int(H*0.90))
    bgd = np.zeros((1, 65), np.float64)
    fgd = np.zeros((1, 65), np.float64)
    try:
        cv2.grabCut(img, mask, rect, bgd, fgd, 4, cv2.GC_INIT_WITH_RECT)
    except Exception:
        return None
    fg = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype("uint8")
    cnts, _ = cv2.findContours(fg, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cnts:
        return None
    cnts = sorted(cnts, key=cv2.contourArea, reverse=True)[:5]
    xs=[]; ys=[]
    for c in cnts:
        x,y,w,h = cv2.boundingRect(c)
        xs += [x, x+w]; ys += [y, y+h]
    x0,x1,y0,y1 = min(xs), max(xs), min(ys), max(ys)
    bw, bh = x1-x0, y1-y0
    if bw < 6 or bh < 6:
        return None
    # shrink to legitimate foreground extents, small margin
    bw = min(W, bw + int(bw*0.03)); bh = min(H, bh + int(bh*0.03))
    return (round((x0 + bw/2.0)/W, 4), round((y0 + bh/2.0)/H, 4),
            round(bw/W, 3), round(bh/H, 3), round(bw*bh/float(W*H), 3))

for cls in ["bel", "ashwagandha", "tulshi"]:
    d = os.path.join(YOLO, "images", "train")
    files = [f for f in os.listdir(d) if f.startswith(cls) and f.endswith((".jpg", ".jpeg", ".png"))]
    files = files[:25]
    print("==", cls, "sample", len(files), "==")
    covs = []
    n_ok = 0; n_full = 0
    for f in files:
        r = grabcut_box(os.path.join(d, f))
        if r is None:
            continue
        n_ok += 1
        covs.append(r[4])
        if r[2] >= 0.9 and r[3] >= 0.9:
            n_full += 1
    if covs:
        import statistics
        print("  ok:", n_ok, "| full(>=0.9x0.9):", n_full,
              "| coverage mean=%.3f min=%.3f max=%.3f" % (statistics.mean(covs), min(covs), max(covs)))
    else:
        print("  ok: 0")