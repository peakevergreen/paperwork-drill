"""Turn the rendered records into test images: clean scans, phone photos, rough photos, blocked photos.

The "photos" are simulated: the page is laid on a made-up surface, tilted, lit unevenly,
blurred, given sensor noise and saved as JPEG. Nothing here is a real photograph.

usage: python3 photos.py <build dir> <out dir> [image id ...]
"""
import json
import os
import sys

import cv2
import numpy as np

BUILD, OUT = sys.argv[1], sys.argv[2]
os.makedirs(os.path.join(OUT, "photos"), exist_ok=True)
SPECS = {s["id"]: s for s in json.load(open(os.path.join(BUILD, "specs.json")))}
BOXES = json.load(open(os.path.join(BUILD, "boxes.json")))
FW, FH = 2448, 3264  # 8 megapixel portrait frame
PW, PH = 2550, 3300  # page render, 300 DPI letter


def smooth_noise(rng, h, w, scale, octaves=1):
    out = np.zeros((h, w), np.float32)
    amp, total = 1.0, 0.0
    for o in range(octaves):
        s = max(2, int(scale / (2 ** o)))
        small = rng.random((h // s + 2, w // s + 2)).astype(np.float32)
        out += amp * cv2.resize(small, (w, h), interpolation=cv2.INTER_CUBIC)
        total += amp
        amp *= 0.5
    return out / total


def surface(rng, kind, h, w):
    if kind == "wood":
        base = np.array([72, 108, 150], np.float32)  # BGR
        grain = smooth_noise(rng, 1, w, 14, 3)
        grain = np.repeat(grain, h, axis=0)
        drift = smooth_noise(rng, h, w, 420, 2)
        xs = (np.arange(w)[None, :] + 60 * drift).astype(np.float32)
        g = cv2.remap(grain, xs, np.repeat(np.arange(h, dtype=np.float32)[:, None], w, 1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        tone = 0.72 + 0.5 * g + 0.12 * smooth_noise(rng, h, w, 700)
        img = base[None, None, :] * tone[..., None]
        for x in range(int(rng.integers(200, 500)), w, int(rng.integers(520, 760))):
            img[:, x:x + 5] *= 0.62
    elif kind == "granite":
        img = np.full((h, w, 3), (176, 180, 184), np.float32)
        for scale, amp, col in ((6, 70, (-1, -1, -1)), (18, 46, (-1, -0.9, -0.8)), (60, 30, (0.6, 0.8, 1.0))):
            n = smooth_noise(rng, h, w, scale)
            mask = np.clip((n - 0.56) * 6, 0, 1)
            img += amp * mask[..., None] * np.array(col, np.float32)
    elif kind == "dark":
        img = np.full((h, w, 3), (52, 46, 42), np.float32)
        img *= (0.85 + 0.3 * smooth_noise(rng, h, w, 900, 2))[..., None]
        img += 6 * (rng.random((h, w, 1)).astype(np.float32) - 0.5)
    elif kind == "fabric":
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        weave = 0.5 + 0.25 * np.sin(xx / 3.1) * np.sin(yy / 3.1)
        fold = smooth_noise(rng, h, w, 500, 2)
        img = np.array([150, 132, 96], np.float32)[None, None, :] * (0.7 + 0.25 * weave + 0.35 * fold)[..., None]
    else:
        raise ValueError(kind)
    return np.clip(img, 0, 255)


def paper_effects(rng, page, cfg):
    img = page.astype(np.float32)
    h, w = img.shape[:2]
    tint = cfg.get("tint", 0.0)
    if tint:
        img *= np.array([1 - 0.10 * tint, 1 - 0.03 * tint, 1.0], np.float32)  # warm the paper (BGR)
    crumple = cfg.get("crumple", 0.0)
    if crumple:
        n = smooth_noise(rng, h, w, 260, 3)
        gy, gx = np.gradient(cv2.GaussianBlur(n, (0, 0), 9))
        k = 900 * crumple
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        img = cv2.remap(img, xx + k * gx * 6, yy + k * gy * 6, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        shade = 1 + np.clip((gx + gy) * 120 * crumple, -0.22, 0.16)
        img *= shade[..., None]
    for frac in cfg.get("folds", []):
        y = int(h * frac)
        band = np.exp(-((np.arange(h) - y) ** 2) / (2 * 9.0 ** 2)).astype(np.float32)
        side = np.tanh((np.arange(h) - y) / 30.0).astype(np.float32)
        img *= (1 - 0.16 * band + 0.035 * side)[:, None, None]
    return np.clip(img, 0, 255)


def quad_for(cfg):
    """Where the page corners land in the frame."""
    fw, fh = cfg["frame"]
    s = cfg["scale"] * fh / PH
    w, h = PW * s, PH * s
    cx, cy = fw / 2 + cfg.get("dx", 0) * fw, fh / 2 + cfg.get("dy", 0) * fh
    pts = np.array([[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]], np.float32)
    kt, kl = cfg.get("ktop", 0.0), cfg.get("kleft", 0.0)  # perspective: top edge narrower, left edge shorter
    pts[0, 0] += kt * w / 2
    pts[1, 0] -= kt * w / 2
    pts[0, 1] += abs(kt) * h * 0.06
    pts[1, 1] += abs(kt) * h * 0.06
    pts[0, 1] += kl * h / 2
    pts[3, 1] -= kl * h / 2
    a = np.deg2rad(cfg.get("rot", 0.0))
    R = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]], np.float32)
    return (pts @ R.T + np.array([cx, cy], np.float32)).astype(np.float32)


def to_frame(H, box):
    x0, y0, x1, y1 = box
    pts = np.array([[[x0, y0]], [[x1, y0]], [[x1, y1]], [[x0, y1]]], np.float32)
    return cv2.perspectiveTransform(pts, H).reshape(4, 2)


def soft_mask(shape, poly, blur):
    m = np.zeros(shape[:2], np.float32)
    cv2.fillPoly(m, [np.round(poly).astype(np.int32)], 1.0, lineType=cv2.LINE_AA)
    return cv2.GaussianBlur(m, (0, 0), blur) if blur else m


def capsule(p0, p1, r, n=40):
    d = np.array(p1, np.float32) - np.array(p0, np.float32)
    ang = np.arctan2(d[1], d[0])
    a1 = np.linspace(ang - np.pi / 2, ang + np.pi / 2, n)
    a2 = np.linspace(ang + np.pi / 2, ang + 3 * np.pi / 2, n)
    tip = np.stack([p1[0] + r * np.cos(a1), p1[1] + r * np.sin(a1)], 1)
    base = np.stack([p0[0] + r * np.cos(a2), p0[1] + r * np.sin(a2)], 1)
    return np.concatenate([tip, base]).astype(np.float32)


def add_thumb(rng, img, target, frame):
    """A thumb reaching in from the nearest side edge and covering the target field."""
    fw, fh = frame
    cx, cy = target.mean(axis=0)
    span = target.max(axis=0) - target.min(axis=0)
    from_left = cx < fw / 2
    r = max(span[1] * 1.9, 150)
    tipx = target[:, 0].max() + r * 0.55 if from_left else target[:, 0].min() - r * 0.55
    p0 = (-r if from_left else fw + r, cy + r * 0.55)
    p1 = (tipx, cy - r * 0.05)
    poly = capsule(p0, p1, r)
    shadow = soft_mask(img.shape, poly + np.array([22, 30], np.float32), 34)
    img *= (1 - 0.42 * shadow)[..., None]
    m = soft_mask(img.shape, poly, 3.5)
    dist = cv2.distanceTransform((m > 0.5).astype(np.uint8), cv2.DIST_L2, 5)
    shade = np.clip(dist / (r * 0.9), 0, 1) ** 0.6
    skin = np.array([128, 152, 205], np.float32)[None, None, :] * (0.62 + 0.42 * shade)[..., None]
    skin += 5 * (rng.random(img.shape[:2] + (1,)).astype(np.float32) - 0.5)
    img[:] = img * (1 - m[..., None]) + skin * m[..., None]
    # nail
    d = np.array(p1, np.float32) - np.array(p0, np.float32)
    d /= np.linalg.norm(d)
    nc = np.array(p1, np.float32) - d * r * 0.15
    nail = cv2.ellipse2Poly((int(nc[0]), int(nc[1])), (int(r * 0.62), int(r * 0.52)), int(np.degrees(np.arctan2(d[1], d[0]))), 0, 360, 6).astype(np.float32)
    nm = soft_mask(img.shape, nail, 5) * m
    img[:] = img * (1 - 0.55 * nm[..., None]) + np.array([172, 186, 226], np.float32) * 0.55 * nm[..., None]
    return m


def add_note(rng, img, target, color=(120, 222, 245), pad=2.4, rot=None, side=None, shift=(0.0, 0.0)):
    """A sticky note stuck over the target field."""
    span = target.max(axis=0) - target.min(axis=0)
    side = side or max(span[0] * 1.5, span[1] * pad, 380)
    c = target.mean(axis=0) + np.array(shift, np.float32) * side
    a = np.deg2rad(rng.uniform(-9, 9) if rot is None else rot)
    R = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]], np.float32)
    sq = np.array([[-side / 2, -side / 2], [side / 2, -side / 2], [side / 2, side / 2], [-side / 2, side / 2]], np.float32) @ R.T + c
    shadow = soft_mask(img.shape, sq + np.array([10, 14], np.float32), 16)
    img *= (1 - 0.35 * shadow)[..., None]
    m = soft_mask(img.shape, sq, 1.2)
    note = np.array(color, np.float32)[None, None, :] * (0.93 + 0.1 * smooth_noise(rng, img.shape[0], img.shape[1], 400))[..., None]
    img[:] = img * (1 - m[..., None]) + note * m[..., None]
    return m


def add_receipt(rng, img, target, shift=(0.0, 0.0)):
    """A paper receipt lying across the target field."""
    span = target.max(axis=0) - target.min(axis=0)
    w, h = max(span[0] * 2.3, 760), max(span[1] * 6.5, 520)
    c = target.mean(axis=0) + np.array(shift, np.float32) * np.array([w, h], np.float32)
    a = np.deg2rad(rng.uniform(-14, -6))
    R = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]], np.float32)
    local = np.array([[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]], np.float32)
    quad = local @ R.T + c + np.array([w * 0.12, h * 0.05], np.float32)
    shadow = soft_mask(img.shape, quad + np.array([12, 16], np.float32), 18)
    img *= (1 - 0.38 * shadow)[..., None]
    m = soft_mask(img.shape, quad, 1.2)
    paper = np.full(img.shape, 244, np.float32) * (0.95 + 0.07 * smooth_noise(rng, img.shape[0], img.shape[1], 300))[..., None]
    img[:] = img * (1 - m[..., None]) + paper * m[..., None]
    # faint printed lines so it reads as a receipt, with no dates on it
    lines = ["CORNER MARKET", "thank you", "------------------", "coffee beans   11.49", "dog treats      6.99", "paper towels    4.25", "------------------", "TOTAL          22.73"]
    for i, t in enumerate(lines):
        p = (np.array([-w / 2 + 40, -h / 2 + 70 + i * (h - 110) / len(lines)], np.float32) @ R.T) + c + np.array([w * 0.12, h * 0.05], np.float32)
        layer8 = np.zeros(img.shape[:2], np.uint8)
        cv2.putText(layer8, t, (int(p[0]), int(p[1])), cv2.FONT_HERSHEY_SIMPLEX, 1.25, 255, 3, cv2.LINE_AA)
        M = cv2.getRotationMatrix2D((float(p[0]), float(p[1])), -np.degrees(a), 1.0)
        layer = cv2.warpAffine(layer8, M, (img.shape[1], img.shape[0])).astype(np.float32) / 255.0
        img *= (1 - 0.72 * layer * m)[..., None]
    return m


def add_glare(img, target, strength=1.0, grow=2.6):
    c = target.mean(axis=0)
    span = target.max(axis=0) - target.min(axis=0)
    rx, ry = span[0] * grow * 0.62 + 120, span[1] * grow * 1.5 + 110
    yy, xx = np.mgrid[0:img.shape[0], 0:img.shape[1]].astype(np.float32)
    g = np.exp(-(((xx - c[0]) / rx) ** 2 + ((yy - c[1]) / ry) ** 2))
    a = np.clip(g * 1.9 * strength, 0, 1)  # flat, fully washed-out core
    img[:] = img + (255 - img) * a[..., None]
    return a


def light(rng, img, cfg):
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ang = cfg.get("light_ang", 0.0)
    ramp = ((xx / w - 0.5) * np.cos(ang) + (yy / h - 0.5) * np.sin(ang))
    illum = 1 + cfg.get("light", 0.0) * ramp * 2
    r2 = ((xx - w / 2) / w) ** 2 + ((yy - h / 2) / h) ** 2
    illum *= 1 - cfg.get("vignette", 0.0) * r2 * 2
    for sh in cfg.get("shadows", []):
        x, y, rw, rh, dark = sh
        m = np.zeros((h, w), np.float32)
        cv2.ellipse(m, (int(x * w), int(y * h)), (int(rw * w), int(rh * h)), cfg.get("shadow_ang", 20), 0, 360, 1.0, -1)
        m = cv2.GaussianBlur(m, (0, 0), 90)
        illum *= 1 - dark * m
    img *= (illum * cfg.get("exposure", 1.0))[..., None]


def camera(rng, img, cfg):
    if cfg.get("blur"):
        img = cv2.GaussianBlur(img, (0, 0), cfg["blur"])
    if cfg.get("motion"):
        n, ang = cfg["motion"]
        k = np.zeros((n, n), np.float32)
        k[n // 2, :] = 1.0 / n
        M = cv2.getRotationMatrix2D((n / 2 - 0.5, n / 2 - 0.5), ang, 1.0)
        k = cv2.warpAffine(k, M, (n, n))
        k /= k.sum()
        img = cv2.filter2D(img, -1, k)
    wb = np.array(cfg.get("wb", (1, 1, 1)), np.float32)
    img = img * wb[None, None, :]
    noise = cfg.get("noise", 0.0)
    if noise:
        lum = rng.normal(0, noise, img.shape[:2]).astype(np.float32)[..., None]
        chroma = rng.normal(0, noise * 0.6, img.shape).astype(np.float32)
        chroma = cv2.GaussianBlur(chroma, (0, 0), 1.2)
        img = img + lum * (0.6 + 0.4 * (1 - img / 255.0)) + chroma
    return np.clip(img, 0, 255)


def make(image_id, doc, cfg):
    rng = np.random.default_rng(cfg["seed"])
    page = cv2.imread(os.path.join(BUILD, "pages", doc + ".png"), cv2.IMREAD_COLOR)
    assert page.shape[:2] == (PH, PW), page.shape
    hidden, unclear, coverage, quads = [], [], {}, {}
    if cfg["cond"] == "scan":
        img = cv2.resize(page, (1700, 2200), interpolation=cv2.INTER_AREA).astype(np.float32)
        M = cv2.getRotationMatrix2D((850, 1100), cfg.get("rot") or 0.0, 1.0)
        if cfg.get("rot"):
            img = cv2.warpAffine(img, M, (1700, 2200), borderValue=(255, 255, 255), flags=cv2.INTER_CUBIC)
        for name, (x0, y0, x1, y1) in BOXES[doc].items():
            pts = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], np.float64) * (1700 / PW)
            quads[name] = pts @ M[:, :2].T + M[:, 2]
        img = np.clip(img * cfg.get("exposure", 1.0), 0, 255)
        q = cfg.get("jpeg", 90)
    else:
        fw, fh = cfg["frame"]
        page = paper_effects(rng, page, cfg)
        quad = quad_for(cfg)
        src = np.array([[0, 0], [PW, 0], [PW, PH], [0, PH]], np.float32)
        H = cv2.getPerspectiveTransform(src, quad)
        bg = surface(rng, cfg["bg"], fh, fw)
        drop = soft_mask(bg.shape, quad + np.array([14, 20], np.float32), 26)
        bg *= (1 - 0.45 * drop)[..., None]
        warped = cv2.warpPerspective(page, H, (fw, fh), flags=cv2.INTER_AREA if cfg["scale"] < 0.8 else cv2.INTER_LINEAR, borderValue=(0, 0, 0))
        mask = cv2.warpPerspective(np.ones((PH, PW), np.float32), H, (fw, fh), flags=cv2.INTER_LINEAR)
        mask = cv2.GaussianBlur(mask, (0, 0), 0.8)
        img = bg * (1 - mask[..., None]) + warped * mask[..., None]
        occ = cfg.get("occlude")
        cover = np.zeros((fh, fw), np.float32)  # 1 where a graded field can no longer be read
        if occ:
            target = to_frame(H, BOXES[doc][occ["field"]])
            if occ["kind"] == "thumb":
                cover = np.maximum(cover, add_thumb(rng, img, target, (fw, fh)))
            elif occ["kind"] == "note":
                cover = np.maximum(cover, add_note(rng, img, target, side=occ.get("side"), shift=occ.get("shift", (0.0, 0.0)), rot=occ.get("rot")))
            elif occ["kind"] == "receipt":
                cover = np.maximum(cover, add_receipt(rng, img, target, shift=occ.get("shift", (0.0, 0.0))))
        light(rng, img, cfg)
        if occ and occ["kind"] == "glare":
            gt = to_frame(H, BOXES[doc][occ["field"]]) + np.array(occ.get("shift_px", (0, 0)), np.float32)
            cover = np.maximum(cover, add_glare(img, gt, occ.get("strength", 1.0), occ.get("grow", 2.6)))
        for extra in cfg.get("glare_spots", []):  # glare that does not touch a graded field
            x, y, rx, ry = extra
            yy, xx = np.mgrid[0:fh, 0:fw].astype(np.float32)
            g = np.exp(-(((xx - x * fw) / (rx * fw)) ** 2 + ((yy - y * fh) / (ry * fh)) ** 2))
            ga = np.clip(g * 0.9, 0, 1)
            img += (255 - img) * ga[..., None]
            cover = np.maximum(cover, ga)
        img = camera(rng, np.clip(img, 0, 255), cfg)
        # how much of each graded field is covered, washed out or outside the frame
        for name, box in BOXES[doc].items():
            poly = to_frame(H, box)
            quads[name] = poly.astype(np.float64)
            full = abs(cv2.contourArea(poly.astype(np.float32)))
            m = np.zeros((fh, fw), np.uint8)
            cv2.fillPoly(m, [np.round(poly).astype(np.int32)], 1)
            inside = float(m.sum())
            in_frame = min(1.0, inside / max(full, 1.0))
            vals = cover[m > 0]
            cov_min = float(vals.min()) if vals.size else 1.0
            cov_max = float(vals.max()) if vals.size else 1.0
            coverage[name] = dict(in_frame=round(in_frame, 3), min=round(cov_min, 3), max=round(cov_max, 3))
            if in_frame < 0.05 or cov_min >= 0.97:
                hidden.append(name)
            elif in_frame < 0.98 or cov_max > 0.5:
                unclear.append(name)
        q = cfg.get("jpeg", 82)
    out = np.clip(img, 0, 255).astype(np.uint8)
    turn = cfg.get("turn", 0)
    if turn:
        h0, w0 = out.shape[:2]
        out = cv2.rotate(out, {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}[turn])
        for name, pts in quads.items():  # keep the field outlines lined up with the turned picture
            x, y = pts[:, 0].copy(), pts[:, 1].copy()
            if turn == 90:
                pts[:, 0], pts[:, 1] = h0 - 1 - y, x
            elif turn == 180:
                pts[:, 0], pts[:, 1] = w0 - 1 - x, h0 - 1 - y
            else:
                pts[:, 0], pts[:, 1] = y, w0 - 1 - x
    path = os.path.join(OUT, "photos", image_id + ".jpg")
    cv2.imwrite(path, out, [cv2.IMWRITE_JPEG_QUALITY, q])
    quads = {k: [[round(float(a), 1), round(float(b), 1)] for a, b in v] for k, v in quads.items()}
    return hidden, unclear, coverage, quads, out.shape[1], out.shape[0], os.path.getsize(path)


P = (FW, FH)
L = (FH, FW)
SURF = ["wood", "granite", "dark", "fabric"]


def photo_cfg(i, seed):
    r = np.random.default_rng(seed)
    return dict(cond="photo", frame=P, seed=seed, bg=SURF[i % 4], scale=float(r.uniform(0.80, 0.88)), dx=float(r.uniform(-0.02, 0.02)), dy=float(r.uniform(-0.02, 0.02)),
                rot=float(r.uniform(-3.5, 3.5)), ktop=float(r.uniform(0.03, 0.09)), kleft=float(r.uniform(-0.025, 0.025)),
                tint=float(r.uniform(0.1, 0.5)), folds=[1 / 3, 2 / 3] if i % 3 == 0 else [],
                light=float(r.uniform(0.10, 0.22)), light_ang=float(r.uniform(0, 6.28)), vignette=0.25, exposure=float(r.uniform(0.86, 0.97)),
                shadows=[(float(r.uniform(0.2, 0.8)), 1.02, 0.42, 0.16, 0.30)] if i % 2 == 0 else [],
                blur=float(r.uniform(0.8, 1.2)), noise=float(r.uniform(2.5, 4.0)), wb=(0.94, 0.99, 1.03), jpeg=82)


def rough_cfg(i, seed):
    r = np.random.default_rng(seed)
    return dict(cond="rough", frame=P, seed=seed, bg=SURF[(i + 2) % 4], scale=float(r.uniform(0.70, 0.80)), dx=float(r.uniform(-0.03, 0.03)), dy=float(r.uniform(-0.03, 0.03)),
                rot=float(r.choice([-1, 1]) * r.uniform(5, 11)), ktop=float(r.uniform(0.12, 0.20)), kleft=float(r.choice([-1, 1]) * r.uniform(0.03, 0.07)),
                tint=float(r.uniform(0.3, 0.8)), folds=[1 / 3, 2 / 3] if i % 2 == 0 else [0.5], crumple=float(r.uniform(0.10, 0.20)),
                light=float(r.uniform(0.25, 0.40)), light_ang=float(r.uniform(0, 6.28)), vignette=0.5, exposure=float(r.uniform(0.62, 0.78)),
                shadows=[(float(r.uniform(0.25, 0.75)), float(r.uniform(0.75, 0.95)), 0.5, 0.22, 0.42)],
                blur=float(r.uniform(1.5, 2.0)), motion=(int(r.choice([5, 7])), float(r.uniform(0, 180))) if i % 2 == 1 else None,
                noise=float(r.uniform(6.0, 9.0)), wb=(0.86, 0.97, 1.06), jpeg=68)


DOC_IDS = ["c01", "c02", "c03", "c04", "c05", "t01", "t02", "t03", "t04", "i01", "i02", "h01", "h02", "h03"]
TURNS = {"c03": 180, "t02": 90, "i01": 270, "h02": 180}  # rough photos saved upside down or sideways
JOBS = []
for i, doc in enumerate(DOC_IDS):
    JOBS.append((f"{doc}-scan", doc, dict(cond="scan", seed=1000 + i, rot=[0.0, 0.35, -0.3, 0.0][i % 4], jpeg=90)))
    JOBS.append((f"{doc}-photo", doc, photo_cfg(i, 2000 + i)))
    rc = rough_cfg(i, 3000 + i)
    rc["turn"] = TURNS.get(doc, 0)
    JOBS.append((f"{doc}-rough", doc, rc))


def blocked(i, seed, **kw):
    c = photo_cfg(i, seed)
    c["cond"] = "blocked"
    c.update(kw)
    return c


JOBS += [
    ("c01-glare", "c01", blocked(1, 4001, occlude=dict(kind="glare", field="rabies_next_due"), shadows=[], bg="granite", expect_hidden=["rabies_next_due"])),
    ("c02-glare", "c02", blocked(2, 4002, occlude=dict(kind="glare", field="rabies_date_given", grow=1.5, shift_px=(-170, 0)), shadows=[], bg="wood", expect_hidden=["rabies_date_given"])),
    ("t01-thumb", "t01", blocked(3, 4003, occlude=dict(kind="thumb", field="pet_name"), bg="dark", dx=0.02, expect_hidden=["pet_name"])),
    ("h01-note", "h01", blocked(0, 4004, occlude=dict(kind="note", field="rabies_next_due", side=430, shift=(0.02, 0.16), rot=-3.0), bg="wood",
                                expect_hidden=["rabies_next_due", "bordetella_next_due"])),
    ("c04-receipt", "c04", blocked(1, 4005, occlude=dict(kind="receipt", field="rabies_next_due", shift=(0.1, -0.02)), bg="fabric",
                                   expect_hidden=["rabies_date_given", "rabies_next_due"])),
    ("i01-cut", "i01", blocked(2, 4006, frame=L, scale=1.52, dy=0.64, dx=0.0, rot=-2.0, ktop=0.04, kleft=0.0, bg="granite", shadows=[], cut=True,
                               expect_hidden=["rabies_next_due", "bordetella_next_due"])),
]

only = set(sys.argv[3:])
manifest = []
for image_id, doc, cfg in JOBS:
    if only and image_id not in only:
        continue
    hidden, unclear, coverage, quads, w, h, size = make(image_id, doc, cfg)
    truth = dict(SPECS[doc]["truth"])
    for name in hidden:
        truth[name] = None
    if unclear:
        print("   UNCLEAR (partly covered, fix the config):", unclear, {k: coverage[k] for k in unclear})
    want = set(cfg.get("expect_hidden", []))
    if set(hidden) != want:
        print("   HIDDEN MISMATCH: expected", sorted(want), "got", sorted(hidden))
    manifest.append(dict(image=image_id, file=f"photos/{image_id}.jpg", doc=doc, kind=SPECS[doc]["kind"], condition=cfg["cond"],
                         blocked_by=(cfg.get("occlude") or {}).get("kind") or ("cut off" if cfg.get("cut") else None),
                         hidden_fields=hidden, unclear_fields=unclear, coverage=coverage, field_quads=quads, turned=cfg.get("turn", 0), width=w, height=h, bytes=size,
                         booking=SPECS[doc]["booking"], truth=truth))
    print(image_id, w, h, f"{size / 1e6:.2f} MB", "hidden:", hidden)
if not only:
    json.dump(manifest, open(os.path.join(OUT, "manifest_full.json"), "w"), indent=1)
    print("total MB", round(sum(m["bytes"] for m in manifest) / 1e6, 1))
