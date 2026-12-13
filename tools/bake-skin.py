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

# --- v5.66 geometry-aware T-zone weight: nose/bridge/forehead vertices splatted
# into UV space, so pore size/oil/redness concentrate where the camera looks
# (nose tip) instead of uniform all-face speckle (v5.65 waxy-flat lesson).
def _acc(i):
    a = j['accessors'][i]; bv = j['bufferViews'][a['bufferView']]
    n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[a['type']]
    return np.frombuffer(binbuf, dtype=np.float32, count=a['count'] * n,
                         offset=bv.get('byteOffset', 0)).reshape(-1, n)
_prim = j['meshes'][0]['primitives'][0]['attributes']
_pos, _uv = _acc(_prim['POSITION']), _acc(_prim['TEXCOORD_0'])
_m = (np.abs(_pos[:, 0]) < .09) & (_pos[:, 1] > -.25) & (_pos[:, 1] < .25)
_tip = _pos[np.where(_m)[0][np.argmax(_pos[_m, 2])]]
_d = np.linalg.norm(_pos - _tip, axis=1)
_w = np.exp(-(_d / .17) ** 2)                                  # nose tip/alae
_w += .55 * np.exp(-((_pos[:, 0] / .07) ** 2)) * np.exp(-(((_pos[:, 1] - .18) / .3) ** 2)) * (_pos[:, 2] > .3)  # bridge
_w += .35 * np.exp(-((_pos[:, 0] / .22) ** 2)) * np.exp(-(((_pos[:, 1] - .48) / .18) ** 2)) * (_pos[:, 2] > .25)  # forehead
_w = np.clip(_w, 0, 1)
tz = np.zeros((S, S), np.float32)
_px = np.clip((_uv[:, 0] * (S - 1)).astype(int), 0, S - 1)
_py = np.clip((_uv[:, 1] * (S - 1)).astype(int), 0, S - 1)  # glTF v origin top = image row
np.maximum.at(tz, (_py, _px), _w)
tz = np.asarray(Image.fromarray((tz * 255).astype(np.uint8))
                .filter(ImageFilter.GaussianBlur(14))).astype(np.float32) / 255.0
tz = np.clip(tz / (tz.max() + 1e-6), 0, 1) * mask
print('tzone peak %.2f mean-in-skin %.3f' % (tz.max(), tz[skin].mean()))

# --- pore height field: clustered micro pits + fine grain + vellus streaks
h = rng.normal(0, 0.14, (S, S)).astype(np.float32)
ys, xs = np.where(skin)
tz_ys, tz_xs = np.where(skin & (tz > .25))  # T-zone pore pool
print('tzone skin px', len(tz_xs))
for _pi in range(56000):  # pores: ~45% concentrated in T-zone, bigger/deeper there
    if _pi % 20 < 9 and len(tz_xs):
        i = rng.integers(len(tz_xs)); x, y = tz_xs[i], tz_ys[i]
    else:
        i = rng.integers(len(xs)); x, y = xs[i], ys[i]
    tw = tz[y, x]
    rad = rng.uniform(0.6, 1.7) * (0.8 + 0.85 * tw); depth = rng.uniform(0.45, 1.15) * (0.8 + 0.7 * tw)
    x0, x1 = max(0, int(x-rad*2)), min(S, int(x+rad*2+1))
    y0, y1 = max(0, int(y-rad*2)), min(S, int(y+rad*2+1))
    yy, xx = np.mgrid[y0:y1, x0:x1]
    h[y0:y1, x0:x1] -= depth * np.exp(-((xx-x)**2 + (yy-y)**2) / (rad*rad))
# skin crease micro-lines: short curved grooves (breaks the waxy smoothness)
for _ in range(900):
    i = rng.integers(len(xs)); x, y = float(xs[i]), float(ys[i]); ang = rng.uniform(0, 6.28)
    for _s in range(int(rng.uniform(8, 30))):
        ang += rng.normal(0, .35); x += np.cos(ang) * 1.8; y += np.sin(ang) * 1.8
        xi, yi = int(x), int(y)
        if 1 <= xi < S - 1 and 1 <= yi < S - 1 and skin[yi, xi]:
            h[yi, xi] -= .5; h[yi + 1, xi] -= .22; h[yi, xi + 1] -= .22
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
# v5.66 nose-wing redness layering: T-zone flush stronger, uneven via blotch
flush = tz * (0.55 + 0.45 * np.clip(blotch * 2 + .5, 0, 1))
out[..., 0] += flush * 13; out[..., 1] -= flush * 4; out[..., 2] -= flush * 5
# darken pore pits slightly brown (deeper brown plugs in T-zone)
pit = np.clip(-h * 1.35, 0, 1) * mask
pitw = pit * (1 + 0.9 * tz)
out[..., 0] -= pitw * 7; out[..., 1] -= pitw * 6.5; out[..., 2] -= pitw * 4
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
rough -= tz*62          # v5.66 oily T-zone sheen pool (nose/bridge glossier)
rough += (1-tz)*14*mask  # cheeks comparatively matte -> oil distribution reads
rough = np.asarray(Image.fromarray(np.clip(rough,40,235).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5))).astype(np.float32)
rmap = np.stack([rough,rough,rough],axis=2)
Image.fromarray(rmap.astype(np.uint8)).save('skin-face-rough.jpg', quality=90)
_diff_img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
_diff_img = _diff_img.filter(ImageFilter.UnsharpMask(radius=2, percent=68, threshold=2))
_diff_img.save('skin-face-diffuse.jpg', quality=92)

# --- normal: perturb original tangent-space normal by pore gradient (skin only)
gy, gx = np.gradient(h)
n = norm / 127.5 - 1.0
_nstr = (1.95 + 0.85 * tz) * mask  # v5.66 pore relief strongest on nose (compensates h range)
n[..., 0] -= gx * _nstr
n[..., 1] += gy * _nstr   # glTF tangent-space, +Y up in texture space
n /= np.linalg.norm(n, axis=2, keepdims=True) + 1e-9
Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8)).save(
    'skin-face-normal.jpg', quality=92)
print('wrote skin-face-diffuse.jpg skin-face-normal.jpg', S)
