#!/usr/bin/env python3
"""Bake pore detail INTO the CC0 head's own UV maps (v5.62).
Lesson from v5.60/61: replacing the face diffuse with a tiled generic skin
texture erases eyes/brows/lips/hair -> 'cannot tell it is a person'.
Here we keep the model's 2048 diffuse/normal and add skin-masked pore
speckle + micro-normal perturbation aligned to the original UVs.
Input: head-cc0.glb (Mint CC0 East Asian Man Head, embedded PBR maps).
Output: skin-face-diffuse.jpg, skin-face-normal.jpg (1536px).
"""
import struct, json, io
import numpy as np
from PIL import Image, ImageFilter

rng = np.random.default_rng(20261213)
d = open('head-cc0.glb', 'rb').read()
ln = struct.unpack('<I', d[12:16])[0]
j = json.loads(d[20:20+ln])
off = 20 + ln
bln = struct.unpack('<I', d[off:off+4])[0]
binbuf = d[off+8:off+8+bln]
imgs = {}
for im in j['images']:
    bv = j['bufferViews'][im['bufferView']]
    data = binbuf[bv.get('byteOffset', 0):bv.get('byteOffset', 0)+bv['byteLength']]
    imgs[im['name']] = Image.open(io.BytesIO(data)).convert('RGB')

S = 1536
diff = np.asarray(imgs['diffuse'].resize((S, S), Image.LANCZOS)).astype(np.float32)
norm = np.asarray(imgs['normal'].resize((S, S), Image.LANCZOS)).astype(np.float32)
r, g, b = diff[..., 0], diff[..., 1], diff[..., 2]
# skin mask: warm, red>green>blue, not hair(dark)/eyes/lips(too red)/white collar
skin = (r > 110) & (r > g + 8) & (g > b + 4) & (r - b < 115) & (r < 252)
skin_img = Image.fromarray((skin * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))
mask = np.asarray(skin_img).astype(np.float32) / 255.0
print('skin coverage %.1f%%' % (100 * skin.mean()))

# --- pore height field: clustered micro pits + fine grain + vellus streaks
h = rng.normal(0, 0.25, (S, S)).astype(np.float32)
ys, xs = np.where(skin)
for _ in range(15000):  # pores
    i = rng.integers(len(xs)); x, y = xs[i], ys[i]
    rad = rng.uniform(0.7, 1.9); depth = rng.uniform(0.5, 1.3)
    x0, x1 = max(0, int(x-rad*2)), min(S, int(x+rad*2+1))
    y0, y1 = max(0, int(y-rad*2)), min(S, int(y+rad*2+1))
    yy, xx = np.mgrid[y0:y1, x0:x1]
    h[y0:y1, x0:x1] -= depth * np.exp(-((xx-x)**2 + (yy-y)**2) / (rad*rad))
h = np.asarray(Image.fromarray(((h - h.min()) / (h.ptp() + 1e-6) * 255).astype(np.uint8))
               .filter(ImageFilter.GaussianBlur(0.6))).astype(np.float32) / 255.0
h = (h - h.mean()) * mask

# --- diffuse: pore shading, redness mottling, sebum sheen variation (skin only)
out = diff.copy()
shade = 1.0 + h * 0.07
for c in range(3):
    out[..., c] = diff[..., c] * shade
blotch = np.asarray(Image.fromarray(
    (rng.random((96, 96)) * 255).astype(np.uint8)).resize((S, S), Image.BICUBIC)
    .filter(ImageFilter.GaussianBlur(18))).astype(np.float32) / 255.0 - 0.5
out[..., 0] += blotch * 26 * mask          # redness
out[..., 1] += blotch * 7 * mask
out[..., 2] -= blotch * 9 * mask
# darken pore pits slightly brown, tiny sebum plugs pale-yellow (sparse)
pit = np.clip(-h * 2.2, 0, 1) * mask
out[..., 0] -= pit * 15; out[..., 1] -= pit * 13; out[..., 2] -= pit * 10
Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save(
    'skin-face-diffuse.jpg', quality=86)

# --- normal: perturb original tangent-space normal by pore gradient (skin only)
gy, gx = np.gradient(h)
n = norm / 127.5 - 1.0
n[..., 0] -= gx * 1.4 * mask
n[..., 1] += gy * 1.4 * mask   # glTF tangent-space, +Y up in texture space
n /= np.linalg.norm(n, axis=2, keepdims=True) + 1e-9
Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8)).save(
    'skin-face-normal.jpg', quality=88)
print('wrote skin-face-diffuse.jpg skin-face-normal.jpg', S)
