"""Cut each graded field out of each test image, turned upright, for a human legibility check and for figures.

usage: python3 crops.py <out dir> <review dir> [condition ...]
"""
import json
import os
import sys

import cv2
import numpy as np

OUT, REVIEW = sys.argv[1], sys.argv[2]
conds = set(sys.argv[3:])
manifest = json.load(open(os.path.join(OUT, "manifest_full.json")))
FIELDS = ["pet_name", "rabies_date_given", "rabies_next_due", "bordetella_date_given", "bordetella_next_due"]


def crop(img, quad, pad=(0.55, 0.9)):
    q = np.array(quad, np.float32)
    w = (np.linalg.norm(q[1] - q[0]) + np.linalg.norm(q[2] - q[3])) / 2
    h = (np.linalg.norm(q[3] - q[0]) + np.linalg.norm(q[2] - q[1])) / 2
    px, py = max(30, pad[0] * h * 2), max(18, pad[1] * h)
    dst = np.array([[px, py], [px + w, py], [px + w, py + h], [px, py + h]], np.float32)
    H = cv2.getPerspectiveTransform(q, dst)
    return cv2.warpPerspective(img, H, (int(w + 2 * px), int(h + 2 * py)), flags=cv2.INTER_CUBIC, borderValue=(40, 40, 40))


def main():
    tiles = {}
    for m in manifest:
        if conds and m["condition"] not in conds:
            continue
        img = cv2.imread(os.path.join(OUT, m["file"]))
        for f in FIELDS:
            if f not in m["field_quads"]:
                continue
            c = crop(img, m["field_quads"][f])
            hidden = f in m["hidden_fields"]
            label = f"{m['image']} {f.replace('bordetella', 'bord').replace('rabies', 'rab').replace('_date', '').replace('_next', '')}: " + ("HIDDEN" if hidden else str(m["truth"][f]))
            tiles.setdefault(m["condition"], []).append((label, c))
    for cond, items in tiles.items():
        cols, tw, th = 4, 520, 150
        per = 40
        for start in range(0, len(items), per):
            chunk = items[start:start + per]
            rows = (len(chunk) + cols - 1) // cols
            sheet = np.full((rows * (th + 30), cols * tw, 3), 255, np.uint8)
            for i, (label, c) in enumerate(chunk):
                r, cc = divmod(i, cols)
                s = min((tw - 10) / c.shape[1], th / c.shape[0], 1.6)
                c2 = cv2.resize(c, (max(1, int(c.shape[1] * s)), max(1, int(c.shape[0] * s))), interpolation=cv2.INTER_CUBIC if s > 1 else cv2.INTER_AREA)
                y0, x0 = r * (th + 30) + 26, cc * tw + 5
                sheet[y0:y0 + c2.shape[0], x0:x0 + c2.shape[1]] = c2
                cv2.putText(sheet, label, (x0, y0 - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 160), 1, cv2.LINE_AA)
            path = os.path.join(REVIEW, f"crops_{cond}_{start // per + 1}.jpg")
            cv2.imwrite(path, sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
            print(path, sheet.shape, len(chunk))


main()
