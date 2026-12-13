#!/usr/bin/env python3
"""Bake pore detail INTO the CC0 head's own UV maps (v5.62).
Lesson from v5.60/61: replacing the face diffuse with a tiled generic skin
texture erases eyes/brows/lips/hair -> 'cannot tell it is a person'.
Here we keep the model's 2048 diffuse/normal and add skin-masked pore
speckle + micro-normal perturbation aligned to the original UVs.
Input: head-cc0.glb (Mint CC0 East Asian Man Head, embedded PBR maps).
Output: skin-face-*.jpg at native 2048px (v5.65 clarity: no downscale).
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

S = 2048  # v5.65 native resolution, was 1536 downscale = blurry on device
diff = np.asarray(imgs['diffuse'].resize((S, S), Image.LANCZOS)).astype(np.float32)
norm = np.asarray(imgs['normal'].resize((S, S), Image.LANCZOS)).astype(np.float32)
r, g, b = diff[..., 0], diff[..., 1], diff[..., 2]
# skin mask: warm, red>green>blue, not hair(dark)/eyes/lips(too red)/white collar
skin = (r > 110) & (r > g + 8) & (g > b + 4) & (r - b < 115) & (r < 252)
skin_img = Image.fromarray((skin * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))
mask = np.asarray(skin_img).astype(np.float32) / 255.0
print('skin coverage %.1f%%' % (100 * skin.mean()))

# --- pore height field: clustered micro pits + fine grain + vellus streaks
h = rng.normal(0, 0.14, (S, S)).astype(np.float32)
ys, xs = np.where(skin)
for _ in range(52000):  # pores, density scaled for 2048
    i = rng.integers(len(xs)); x, y = xs[i], ys[i]
    rad = rng.uniform(0.6, 1.7); depth = rng.uniform(0.45, 1.15)
    x0, x1 = max(0, int(x-rad*2)), min(S, int(x+rad*2+1))
    y0, y1 = max(0, int(y-rad*2)), min(S, int(y+rad*2+1))
    yy, xx = np.mgrid[y0:y1, x0:x1]
    h[y0:y1, x0:x1] -= depth * np.exp(-((xx-x)**2 + (yy-y)**2) / (rad*rad))
h = np.asarray(Image.fromarray(((h - h.min()) / (h.ptp() + 1e-6) * 255).astype(np.uint8))
               .filter(ImageFilter.GaussianBlur(1.0))).astype(np.float32) / 255.0
h = (h - h.mean()) * mask

# --- diffuse: pore shading, redness mottling, sebum sheen variation (skin only)
out = diff.copy()
shade = 1.0 + h * 0.03
for c in range(3):
    out[..., c] = diff[..., c] * shade
blotch = np.asarray(Image.fromarray(
    (rng.random((96, 96)) * 255).astype(np.uint8)).resize((S, S), Image.BICUBIC)
    .filter(ImageFilter.GaussianBlur(18))).astype(np.float32) / 255.0 - 0.5
out[..., 0] += blotch * 34 * mask          # redness
out[..., 1] += blotch * 7 * mask
out[..., 2] -= blotch * 9 * mask
# darken pore pits slightly brown, tiny sebum plugs pale-yellow (sparse)
pit = np.clip(-h * 1.35, 0, 1) * mask
out[..., 0] -= pit * 7; out[..., 1] -= pit * 6; out[..., 2] -= pit * 4
# capillaries: thin red random walks on skin; sparse moles/freckles
for _ in range(150):
    i = rng.integers(len(xs)); x, y = float(xs[i]), float(ys[i]); ang = rng.uniform(0, 6.28)
    for _s in range(int(rng.uniform(6, 26))):
        ang += rng.normal(0, .55); x += np.cos(ang)*1.6; y += np.sin(ang)*1.6
        xi, yi = int(x), int(y)
        if 0 <= xi < S and 0 <= yi < S and skin[yi, xi]:
            out[yi, xi, 0] += 9; out[yi, xi, 1] -= 4; out[yi, xi, 2] -= 3
for _ in range(90):
    i = rng.integers(len(xs)); x, y = xs[i], ys[i]; rad = rng.uniform(.8, 2.6)
    x0,x1,y0,y1 = max(0,int(x-rad*2)),min(S,int(x+rad*2+1)),max(0,int(y-rad*2)),min(S,int(y+rad*2+1))
    yy,xx = np.mgrid[y0:y1,x0:x1]; g = np.exp(-((xx-x)**2+(yy-y)**2)/(rad*rad))*mask[y0:y1,x0:x1]
    out[y0:y1,x0:x1,0] -= g*38; out[y0:y1,x0:x1,1] -= g*30; out[y0:y1,x0:x1,2] -= g*20
# warm grade: kill waxy pale, deepen saturation on skin only
lum = (0.299*out[...,0]+0.587*out[...,1]+0.114*out[...,2])[...,None]
sat = 1.0 + 0.16*mask[...,None]
out = lum + (out-lum)*sat
out[...,0] *= (1-0.015*mask); out[...,1] *= (1-0.045*mask); out[...,2] *= (1-0.085*mask)
# roughness map: green channel; oily pools (dark=glossy) in blotch lows + pore pits glossy
rough = np.full((S,S), 168.0)
oil = np.clip(-blotch*2.4, 0, 1)
rough -= oil*55*mask; rough -= pit*8; rough += np.clip(blotch*2,0,1)*26*mask
rough = np.asarray(Image.fromarray(np.clip(rough,40,235).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5))).astype(np.float32)
rmap = np.stack([rough,rough,rough],axis=2)
Image.fromarray(rmap.astype(np.uint8)).save('skin-face-rough.jpg', quality=90)
Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save(
    'skin-face-diffuse.jpg', quality=90)

# --- normal: perturb original tangent-space normal by pore gradient (skin only)
gy, gx = np.gradient(h)
n = norm / 127.5 - 1.0
n[..., 0] -= gx * 1.35 * mask
n[..., 1] += gy * 1.35 * mask   # glTF tangent-space, +Y up in texture space
n /= np.linalg.norm(n, axis=2, keepdims=True) + 1e-9
Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8)).save(
    'skin-face-normal.jpg', quality=92)
print('wrote skin-face-diffuse.jpg skin-face-normal.jpg', S)
