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

rng = np.random.default_rng(20261215)  # v5.69 seed kept for comparability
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

# --- geometry-aware regional weights (v5.66 T-zone, v5.67 cheeks/forehead/
# chin/groove, v5.70 forehead centre+creases, v5.71 nostril/philtrum band).
# v5.72 bake v8 ROOT-CAUSE FIX for mouth/philtrum square facets: the old
# _splat() dotted vertex weights into UV and blurred them; in the scattered
# island atlas each island then carried a different weight level, so every
# diffuse/rough/normal layer multiplied by a weight jumped tone at island
# edges = square patches (proven: facets persist with normalMap off and
# with welded vertex normals, vanish with the ORIGINAL diffuse). Weights are
# now per-vertex geometry formulas rasterised barycentrically through the
# triangles, so the field is continuous across islands (coincident seam
# vertices share the same formula value).
def _acc(i):
    a = j['accessors'][i]; bv = j['bufferViews'][a['bufferView']]
    n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[a['type']]
    return np.frombuffer(binbuf, dtype=np.float32, count=a['count'] * n,
                         offset=bv.get('byteOffset', 0)).reshape(-1, n)
_prim = j['meshes'][0]['primitives'][0]['attributes']
_pos, _uv, _nor = _acc(_prim['POSITION']), _acc(_prim['TEXCOORD_0']), _acc(_prim['NORMAL'])
_idx_acc = j['accessors'][j['meshes'][0]['primitives'][0]['indices']]
_idx = np.frombuffer(binbuf, dtype=np.uint32, count=_idx_acc['count'],
                     offset=j['bufferViews'][_idx_acc['bufferView']].get('byteOffset', 0)).reshape(-1, 3)
_px = np.clip((_uv[:, 0] * (S - 1)).astype(int), 0, S - 1)
_py = np.clip((_uv[:, 1] * (S - 1)).astype(int), 0, S - 1)  # glTF v origin top = image row
_ax, _ay, _az = np.abs(_pos[:, 0]), _pos[:, 1], _pos[:, 2]
_m = (_ax < .09) & (_pos[:, 1] > -.25) & (_pos[:, 1] < .25)
_tip = _pos[np.where(_m)[0][np.argmax(_pos[_m, 2])]]
_d = np.linalg.norm(_pos - _tip, axis=1)
_vw = {}
_vw['tz'] = np.clip(np.exp(-(_d / .17) ** 2)
    + .55 * np.exp(-((_pos[:, 0] / .07) ** 2)) * np.exp(-(((_pos[:, 1] - .18) / .3) ** 2)) * (_pos[:, 2] > .3)
    + .35 * np.exp(-((_pos[:, 0] / .22) ** 2)) * np.exp(-(((_pos[:, 1] - .48) / .18) ** 2)) * (_pos[:, 2] > .25), 0, 1)
_vw['cheek'] = np.exp(-((_ax - .30) / .15) ** 2) * np.exp(-((_ay + .02) / .24) ** 2) * (_az > .18)
_vw['fore'] = np.exp(-((_pos[:, 0] / .30) ** 2)) * np.exp(-(((_ay - .58) / .20) ** 2)) * (_az > .22)
_vw['chin'] = np.exp(-((_pos[:, 0] / .20) ** 2)) * np.exp(-(((_ay + .66) / .17) ** 2)) * (_az > .05)
_vw['groove'] = np.exp(-(((_ax - .135) / .045) ** 2)) * np.exp(-(((_ay + .20) / .13) ** 2)) * (_az > .35)
_vw['nostril'] = np.exp(-(((_ax - .075) / .035) ** 2)) * np.exp(-(((_ay + .30) / .07) ** 2)) * (_az > .30)
_vw['philtrum'] = np.exp(-((_pos[:, 0] / .075) ** 2)) * np.exp(-(((_ay + .44) / .09) ** 2)) * (_az > .25)
_vw['phil_groove'] = np.exp(-((_pos[:, 0] / .016) ** 2)) * np.exp(-(((_ay + .44) / .085) ** 2)) * (_az > .25)
_vw['phil_ridge'] = np.exp(-(((_ax - .038) / .014) ** 2)) * np.exp(-(((_ay + .44) / .085) ** 2)) * (_az > .25)
_vw['fc'] = np.exp(-((_pos[:, 0] / .19) ** 2)) * np.exp(-(((_ay - .52) / .20) ** 2)) * (_az > .30)
_vw['mouth'] = np.exp(-((_pos[:, 0] / .30) ** 2)) * np.exp(-(((_ay + .45) / .16) ** 2)) * (_az > .10)
_crease_raw = np.zeros_like(_ay); _ridge_raw = np.zeros_like(_ay)
for _y0, _amp in [(.40, .55), (.48, .85), (.56, 1.0), (.64, .7)]:
    _env = np.exp(-((_pos[:, 0] / .24) ** 2)) * (_az > .30)
    _crease_raw += _amp * np.exp(-(((_ay - _y0) / .014) ** 2)) * _env
    _ridge_raw += _amp * np.exp(-(((_ay - (_y0 - .028)) / .016) ** 2)) * _env
_vw['crease'] = np.clip(_crease_raw, 0, 1); _vw['ridge'] = np.clip(_ridge_raw, 0, 1)
# geometry-space smoothed base colour (across islands, normal-weighted so
# lip/nostril folds are not smeared); blended into the base diffuse below.
_vcol = diff[_py, _px].copy(); _vskin = skin[_py, _px]
_cell = 0.045; _grid = {}
for _i in range(len(_pos)):
    if _vskin[_i]:
        _grid.setdefault(tuple(np.floor(_pos[_i] / _cell).astype(int)), []).append(_i)
_vsmooth = _vcol.copy()
for _i in range(len(_pos)):
    if not _vskin[_i]:
        continue
    _k = np.floor(_pos[_i] / _cell).astype(int); _acc_c = np.zeros(3); _acc_w = 0.0
    for _dx in (-1, 0, 1):
        for _dy in (-1, 0, 1):
            for _dz in (-1, 0, 1):
                for _j in _grid.get((_k[0]+_dx, _k[1]+_dy, _k[2]+_dz), ()):
                    _d2 = float(((_pos[_j] - _pos[_i]) ** 2).sum())
                    if _d2 > _cell * _cell:
                        continue
                    _nd = max(0.0, float((_nor[_j] * _nor[_i]).sum()))
                    _w = np.exp(-_d2 / (2 * 0.026 ** 2)) * _nd * _nd
                    _acc_c += _vcol[_j] * _w; _acc_w += _w
    if _acc_w > 0:
        _vsmooth[_i] = _acc_c / _acc_w
# one barycentric raster pass: all weight channels + smoothed colour.
# ALL triangles rasterise (not only all-skin ones) so no covered/uncovered
# patchwork can appear; skin masking happens in the blend, not coverage.
_wkeys = list(_vw.keys())
_chan = np.stack([_vw[k] for k in _wkeys] + [_vsmooth[:, 0] / 255, _vsmooth[:, 1] / 255, _vsmooth[:, 2] / 255], axis=1).astype(np.float32)
_rast = np.zeros((S, S, _chan.shape[1]), np.float32); _rast_w = np.zeros((S, S), np.float32)
_uvpx = _uv * (S - 1)
for _tri in _idx:
    _p = _uvpx[_tri]
    _x0, _x1 = max(0, int(_p[:, 0].min())), min(S - 1, int(_p[:, 0].max()) + 1)
    _y0, _y1 = max(0, int(_p[:, 1].min())), min(S - 1, int(_p[:, 1].max()) + 1)
    if _x1 - _x0 > 220 or _y1 - _y0 > 220:
        continue  # seam-spanning triangle, not a real island
    _yy, _xx = np.mgrid[_y0:_y1 + 1, _x0:_x1 + 1]
    _den = ((_p[1, 1] - _p[2, 1]) * (_p[0, 0] - _p[2, 0]) +
            (_p[2, 0] - _p[1, 0]) * (_p[0, 1] - _p[2, 1]))
    if abs(_den) < 1e-6:
        continue
    _a = ((_p[1, 1] - _p[2, 1]) * (_xx - _p[2, 0]) + (_p[2, 0] - _p[1, 0]) * (_yy - _p[2, 1])) / _den
    _b = ((_p[2, 1] - _p[0, 1]) * (_xx - _p[2, 0]) + (_p[0, 0] - _p[2, 0]) * (_yy - _p[2, 1])) / _den
    _c = 1 - _a - _b
    _inside = (_a >= -0.02) & (_b >= -0.02) & (_c >= -0.02)
    if not _inside.any():
        continue
    _col = _a[..., None] * _chan[_tri[0]] + _b[..., None] * _chan[_tri[1]] + _c[..., None] * _chan[_tri[2]]
    _sub = _rast[_y0:_y1 + 1, _x0:_x1 + 1]; _subw = _rast_w[_y0:_y1 + 1, _x0:_x1 + 1]
    _sub[_inside] += _col[_inside]; _subw[_inside] += 1.0
_has = _rast_w > 0
_rast[_has] /= _rast_w[_has][..., None]
def _wmap(name, blur=2):
    m = _rast[..., _wkeys.index(name)]
    m = np.asarray(Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8))
                   .filter(ImageFilter.GaussianBlur(blur))).astype(np.float32) / 255.0
    return np.clip(m, 0, 1) * mask
tz = _wmap('tz'); cheek_w = _wmap('cheek', 4); fore_w = _wmap('fore', 7); chin_w = _wmap('chin', 4)  # v5.72 wide weights blur more: no visible field boundary at hairline
groove_w = _wmap('groove'); nostril_w = _wmap('nostril'); philtrum_w = _wmap('philtrum')
_phil_groove = _wmap('phil_groove'); _phil_ridge = _wmap('phil_ridge'); fc_w = _wmap('fc', 7)
crease_w = _wmap('crease'); ridge_w = _wmap('ridge'); mouth_w = _wmap('mouth', 4)
_smooth = _rast[..., len(_wkeys):] * 255.0
print('tzone peak %.2f mean-in-skin %.3f' % (tz.max(), tz[skin].mean()))
for _nm, _wm in [('cheek', cheek_w), ('forehead', fore_w), ('chin', chin_w), ('groove', groove_w), ('nostril', nostril_w), ('philtrum', philtrum_w), ('fore_center', fc_w), ('crease', crease_w)]:
    print(_nm, 'peak %.2f mean-in-skin %.3f' % (_wm.max(), _wm[skin].mean()))

# --- pore height field: clustered micro pits + fine grain + vellus streaks
h = rng.normal(0, 0.14, (S, S)).astype(np.float32)
ys, xs = np.where(skin)
def _pool(wm, thr=.25):
    yy, xx = np.where(skin & (wm > thr)); return yy, xx
tz_ys, tz_xs = _pool(tz); ck_ys, ck_xs = _pool(cheek_w)
fh_ys, fh_xs = _pool(fore_w); ch_ys, ch_xs = _pool(chin_w)
gr_ys, gr_xs = _pool(np.maximum(groove_w, nostril_w))  # v5.71 transition band
ph_ys, ph_xs = _pool(philtrum_w)
print('region px tz/cheek/fore/chin', len(tz_xs), len(ck_xs), len(fh_xs), len(ch_xs))
# v5.67 allocation: T 35% / cheek 30% (fine) / forehead 18% / chin 10% / rest
for _pi in range(92000):  # v5.70 forehead-weighted, centre pores bigger/deeper
    _slot = _pi % 100
    if _slot < 32 and len(tz_xs):
        i = rng.integers(len(tz_xs)); x, y = tz_xs[i], tz_ys[i]; _reg = 0
    elif _slot < 52 and len(ck_xs):
        i = rng.integers(len(ck_xs)); x, y = ck_xs[i], ck_ys[i]; _reg = 1
    elif _slot < 78 and len(fh_xs):
        i = rng.integers(len(fh_xs)); x, y = fh_xs[i], fh_ys[i]; _reg = 2
    elif _slot < 84 and len(ch_xs):
        i = rng.integers(len(ch_xs)); x, y = ch_xs[i], ch_ys[i]; _reg = 3
    elif _slot < 90 and len(gr_xs):  # v5.71 groove/nostril pores
        i = rng.integers(len(gr_xs)); x, y = gr_xs[i], gr_ys[i]; _reg = 5
    elif _slot < 96 and len(ph_xs):  # v5.71 philtrum fine pores
        i = rng.integers(len(ph_xs)); x, y = ph_xs[i], ph_ys[i]; _reg = 6
    else:
        i = rng.integers(len(xs)); x, y = xs[i], ys[i]; _reg = 4
    tw = tz[y, x]
    if _reg == 1:   # cheek: finer, shallower (avoid pepper/sandpaper)
        rad = rng.uniform(0.7, 1.7); depth = rng.uniform(0.42, 0.92)  # round2: screen-scale visible
    elif _reg == 2:  # forehead: medium pores under oil sheen
        _fc = fc_w[y, x]
        rad = rng.uniform(0.7, 1.5) * (1 + .2 * _fc); depth = rng.uniform(0.35, 0.7) * (1 + .25 * _fc)  # v5.72 continuous fc weight made forehead coral-bumpy  # v5.70 centre pores read at 390px
    elif _reg == 3:  # chin: coarser, sparser feel
        rad = rng.uniform(0.7, 1.6); depth = rng.uniform(0.4, 0.95)
    elif _reg == 5:  # groove/nostril: deep sebaceous pores in the crease
        rad = rng.uniform(0.7, 1.5); depth = rng.uniform(0.6, 1.2)
    elif _reg == 6:  # philtrum: fine, shallow (visible area, no pepper)
        rad = rng.uniform(0.55, 1.2); depth = rng.uniform(0.5, 1.0)
    else:
        rad = rng.uniform(0.6, 1.7) * (0.8 + 0.85 * tw); depth = rng.uniform(0.45, 1.15) * (0.8 + 0.7 * tw)
    x0, x1 = max(0, int(x-rad*2)), min(S, int(x+rad*2+1))
    y0, y1 = max(0, int(y-rad*2)), min(S, int(y+rad*2+1))
    yy, xx = np.mgrid[y0:y1, x0:x1]
    h[y0:y1, x0:x1] -= depth * np.exp(-((xx-x)**2 + (yy-y)**2) / (rad*rad))
# skin crease micro-lines: short curved grooves (breaks the waxy smoothness)
for _ci in range(2300):  # v5.69  # v5.67: forehead horizontal lines + cheek fine lines
    if _ci < 950 and len(fh_xs):
        i = rng.integers(len(fh_xs)); x, y = float(fh_xs[i]), float(fh_ys[i])
        ang = rng.choice([0, 3.14]) + rng.normal(0, .18)  # horizontal forehead creases
    elif _ci < 1600 and len(ck_xs):
        i = rng.integers(len(ck_xs)); x, y = float(ck_xs[i]), float(ck_ys[i])
        ang = rng.uniform(0, 6.28)
    else:
        i = rng.integers(len(xs)); x, y = float(xs[i]), float(ys[i]); ang = rng.uniform(0, 6.28)
    for _s in range(int(rng.uniform(8, 30))):
        ang += rng.normal(0, .35); x += np.cos(ang) * 1.8; y += np.sin(ang) * 1.8
        xi, yi = int(x), int(y)
        if 1 <= xi < S - 1 and 1 <= yi < S - 1 and skin[yi, xi]:
            h[yi, xi] -= .5; h[yi + 1, xi] -= .22; h[yi, xi + 1] -= .22
h = np.asarray(Image.fromarray(((h - h.min()) / (h.ptp() + 1e-6) * 255).astype(np.uint8))
               .filter(ImageFilter.GaussianBlur(1.0))).astype(np.float32) / 255.0
h = (h - h.mean()) * mask
# v5.70 creases AFTER ptp normalisation: adding them before expanded ptp
# and compressed every pore gradient (normalXY std fell, measured).
h -= crease_w * .17 * mask  # v5.72 continuous crease field is stronger than splat: forehead was coral-bumpy
h += ridge_w * .04 * mask
# v5.71 transition-band relief after ptp (same lesson as creases):
# groove/nostril pocket sinks, philtrum centre groove + twin columns rise.
h -= groove_w * .15 * mask
h -= nostril_w * .19 * mask
h -= _phil_groove * .13 * mask
h += _phil_ridge * .055 * mask

# --- v5.72 bake v8: blend base diffuse toward the geometry-smoothed colour
# (strong in the mouth band, gentle elsewhere) BEFORE the detail layers, so
# pores/blotch/pits still sit on top and lips stay untouched (mask-gated).
_blend = np.clip(0.30 + 0.62 * mouth_w + 0.45 * np.maximum(groove_w, np.maximum(nostril_w, philtrum_w)), 0, 0.94) * mask * _has
_msel = skin & (mouth_w > .3) & _has
_resid_before = np.abs(diff - _smooth)[_msel].mean()
diff = diff * (1 - _blend[..., None]) + _smooth * _blend[..., None]
_resid_after = np.abs(diff - _smooth)[_msel].mean()
print('v8 island-tone residual mouth %.2f -> %.2f (blend max %.2f, mouth coverage %.1f%%)' % (
    _resid_before, _resid_after, _blend.max(), 100 * _has[skin & (mouth_w > .3)].mean()))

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
out[..., 0] += flush * 9; out[..., 1] -= flush * 3; out[..., 2] -= flush * 4  # v5.72 continuous weights cover more area: coefficients rebalanced
# v5.69 finer blotch (320) no blocky cheek patches; v5.67 cheek tone (finer blotch scale) + alar groove shadow layering
blotch2 = np.asarray(Image.fromarray(
    (rng.random((320, 320)) * 255).astype(np.uint8)).resize((S, S), Image.BICUBIC)
    .filter(ImageFilter.GaussianBlur(5))).astype(np.float32) / 255.0 - 0.5
out[..., 0] += blotch2 * 15 * cheek_w; out[..., 1] += blotch2 * 6 * cheek_w
out[..., 2] -= blotch2 * 9 * cheek_w
out[..., 0] += np.clip(blotch2, 0, 1) * 12 * cheek_w  # cheek flush patches
out[..., 0] += blotch2 * 16 * fore_w; out[..., 1] += blotch2 * 5 * fore_w; out[..., 2] -= blotch2 * 4 * fore_w  # v5.69 forehead tone uneven, screen-scale
blotch3 = np.asarray(Image.fromarray(
    (rng.random((180, 180)) * 255).astype(np.uint8)).resize((S, S), Image.BICUBIC)
    .filter(ImageFilter.GaussianBlur(7))).astype(np.float32) / 255.0 - 0.5
out[..., 0] += blotch3 * 22 * fc_w; out[..., 1] += blotch3 * 8 * fc_w; out[..., 2] -= blotch3 * 6 * fc_w  # v5.70 centre medium-scale tone
out[..., 0] -= fc_w * 6; out[..., 1] -= fc_w * 7; out[..., 2] -= fc_w * 6  # de-wash centre (uniform sheen bleached it)
out[..., 0] -= crease_w * 11; out[..., 1] -= crease_w * 9; out[..., 2] -= crease_w * 7  # crease shadow
out[..., 0] += ridge_w * 5; out[..., 1] += ridge_w * 4; out[..., 2] += ridge_w * 2      # ridge highlight
_grv = groove_w * (0.7 + 0.3 * np.clip(blotch * 2 + .5, 0, 1))
out[..., 0] -= _grv * 38; out[..., 1] -= _grv * 30; out[..., 2] -= _grv * 22
# v5.71 nostril-rim pocket shadow + slight flush; philtrum groove shadow,
# column highlight, fine tone unevenness so the band stops reading as plastic
out[..., 0] -= nostril_w * 30; out[..., 1] -= nostril_w * 24; out[..., 2] -= nostril_w * 17
out[..., 0] += np.clip(blotch2, 0, 1) * 9 * nostril_w
out[..., 0] -= _phil_groove * 15; out[..., 1] -= _phil_groove * 12; out[..., 2] -= _phil_groove * 9
out[..., 0] += _phil_ridge * 6; out[..., 1] += _phil_ridge * 5; out[..., 2] += _phil_ridge * 3
out[..., 0] += blotch2 * 15 * philtrum_w; out[..., 1] += blotch2 * 6 * philtrum_w
out[..., 2] -= blotch2 * 6 * philtrum_w
out[..., 0] -= chin_w * 5; out[..., 1] -= chin_w * 5; out[..., 2] -= chin_w * 4  # chin slight shade
# darken pore pits slightly brown (deeper brown plugs in T-zone)
pit = np.clip(-h * 1.35, 0, 1) * mask
pitw = pit * (1 + 0.9 * tz + 0.7 * cheek_w + 0.6 * fore_w + 0.7 * fc_w + 0.4 * chin_w
              + 0.9 * groove_w + 1.0 * nostril_w + 0.8 * philtrum_w)  # v5.71 transition pits read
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
rough -= oil*40*mask; rough -= pit*8; rough += np.clip(blotch*2,0,1)*26*mask
rough -= tz*38          # v5.66 oily T-zone sheen pool (nose/bridge glossier)
rough += (1-tz)*14*mask  # cheeks comparatively matte -> oil distribution reads
rough -= fore_w*26; rough += np.clip(blotch2*2,0,1)*18*fore_w  # v5.70 less uniform sheen (was washing centre flat)
rough -= np.clip(-blotch3*2,0,1)*24*fc_w; rough += np.clip(blotch3*2,0,1)*22*fc_w  # v5.70 centre oil pools vs matte patches = readable sheen contrast
rough += crease_w*22  # creases matte, shadow reads
rough += cheek_w*7; rough -= np.clip(-blotch2*2,0,1)*10*cheek_w  # cheek matte + patchy sheen
rough -= chin_w*9        # chin sebum
rough += groove_w*38      # groove crease stays matte (shadow reads deeper)
rough += nostril_w*30     # v5.71 nostril pocket matte, shadow holds
rough -= philtrum_w*8    # v5.71 philtrum slight sebum sheen vs groove
rough = np.asarray(Image.fromarray(np.clip(rough,40,235).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5))).astype(np.float32)
rmap = np.stack([rough,rough,rough],axis=2)
Image.fromarray(rmap.astype(np.uint8)).save('skin-face-rough.jpg', quality=90)
_diff_img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
_diff_img = _diff_img.filter(ImageFilter.UnsharpMask(radius=2, percent=68, threshold=2))
_diff_img.save('skin-face-diffuse.jpg', quality=92)

# --- normal: perturb original tangent-space normal by pore gradient (skin only)
gy, gx = np.gradient(h)
n = norm / 127.5 - 1.0
_nstr = np.clip(1.85 + 0.8 * tz + 0.45 * cheek_w + 0.25 * fore_w + 0.35 * fc_w + 0.3 * chin_w
                + 1.1 * groove_w + 1.2 * nostril_w + 1.3 * philtrum_w, 0, 3.6) * mask  # v5.72 rebalanced for continuous weights  # v5.71 transition relief
n[..., 0] -= gx * _nstr
n[..., 1] += gy * _nstr   # glTF tangent-space, +Y up in texture space
n /= np.linalg.norm(n, axis=2, keepdims=True) + 1e-9
Image.fromarray(((n * 0.5 + 0.5) * 255).astype(np.uint8)).save(
    'skin-face-normal.jpg', quality=92)
print('wrote skin-face-diffuse.jpg skin-face-normal.jpg', S)
# v5.67 verification stats per region (not just parameters)
_nimg = ((n * 0.5 + 0.5) * 255)
for _nm, _wm in [('tz', tz), ('cheek', cheek_w), ('forehead', fore_w), ('fore_center', fc_w), ('chin', chin_w), ('groove', groove_w), ('nostril', nostril_w), ('philtrum', philtrum_w)]:
    _sel = skin & (_wm > .3)
    if _sel.sum() > 100:
        print('STATS %-8s n=%7d diffuse std %s normalXY std %s rough mean %.1f std %.1f' % (
            _nm, _sel.sum(), np.round(out[_sel].std(axis=0), 1),
            np.round(_nimg[_sel][:, :2].std(axis=0), 2), rough[_sel].mean(), rough[_sel].std()))
print('STATS overall diffuse std', np.round(out[skin].std(axis=0), 1),
      'normalXY std', np.round(_nimg[skin][:, :2].std(axis=0), 2),
      'rough mean %.1f std %.1f' % (rough[skin].mean(), rough[skin].std()))
