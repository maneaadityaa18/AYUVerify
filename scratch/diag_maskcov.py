# Diagnostic: coverage distribution of HSV-derived mask bboxes for all 600 images.
import os, collections
import cv2
import numpy as np
from build_3class_dataset_recover import PREFIX_CLS
YOLO = r"d:\AYUVerify\dataset\yolo_mpbd18"

def mask_bbox(p):
    img = cv2.imread(p)
    if img is None:
        return None, None
    H, W = img.shape[:2]
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    # generic green range to see overall shape
    low = np.array([25, 30, 25], np.uint8); high = np.array([100, 255, 255], np.uint8)
    m = cv2.inRange(hsv, low, high)
    cov = float(cv2.countNonZero(m)) / (W * H)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5,5))
    m = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_CLOSE, k), cv2.MORPH_OPEN, k)
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cnts:
        return None, cov
    cnts = sorted(cnts, key=cv2.contourArea, reverse=True)[:5]
    xs=[]; ys=[]
    for c in cnts:
        x,y,w,h = cv2.boundingRect(c)
        xs += [x, x+w]; ys += [y, y+h]
    x0,x1,y0,y1 = min(xs), max(xs), min(ys), max(ys)
    bw, bh = x1-x0, y1-y0
    cov_box = (bw*bh)/float(W*H)
    return (bw/float(W), bh/float(H), cov_box), cov

covs = collections.defaultdict(list)
vf = collections.Counter()  # cov_of_mask vs famous threshold
for s in ["train","val","test"]:
    d = os.path.join(YOLO, "images", s)
    for f in sorted(os.listdir(d)):
        if not f.lower().endswith((".jpg",".jpeg",".png")): continue
        prefix = os.path.splitext(f)[0].split("_")[0].lower()
        if prefix not in ["bel","ashwagandha","tulshi"]: continue
        r, cov = mask_bbox(os.path.join(d, f))
        cls = os.path.splitext(f)[0].split("_")[0].lower()
        if r is None:
            covs[cls].append(("NOMASK", cov))
        else:
            covs[cls].append((round(r[0],3), round(r[1],3), round(r[2],3)))

for cls in ["bel", "ashwagandha", "tulshi"]:
    rows = covs[cls]
    n = len(rows)
    print("==", cls, "n=", n, "==")
    nomask = sum(1 for r in rows if r[0] == "NOMASK")
    print("  no green mask:", nomask)
    full = sum(1 for r in rows if r[0] != "NOMASK" and r[0] >= 0.9 and r[1] >= 0.9)
    print("  bbox >=0.9x0.9 (frame-filling):", full)
    near_full = sum(1 for r in rows if r[0] != "NOMASK" and r[0] >= 0.8 and r[1] >= 0.8)
    print("  bbox >=0.8x0.8:", near_full)
    med = sum(1 for r in rows if r[0] != "NOMASK" and 0.3 <= r[2] <= 0.85)
    print("  coverage in [0.3,0.85]:", med)