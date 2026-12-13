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
# --- v5.67 regional weights: cheeks/forehead/chin/alar-groove (v5.66 gap:
# cheeks+forehead stayed smooth while nose got detail). Same UV splat route.
def _splat(w, blur=14):
    m = np.zeros((S, S), np.float32)
    np.maximum.at(m, (_py, _px), np.clip(w, 0, 1))
    m = np.asarray(Image.fromarray((m * 255).astype(np.uint8))
                   .filter(ImageFilter.GaussianBlur(blur))).astype(np.float32) / 255.0
    return np.clip(m / (m.max() + 1e-6), 0, 1) * mask
_ax, _ay, _az = np.abs(_pos[:, 0]), _pos[:, 1], _pos[:, 2]
cheek_w = _splat(np.exp(-((_ax - .30) / .15) ** 2) * np.exp(-((_ay + .02) / .24) ** 2) * (_az > .18))
fore_w = _splat(np.exp(-((_pos[:, 0] / .30) ** 2)) * np.exp(-(((_ay - .58) / .20) ** 2)) * (_az > .22))
chin_w = _splat(np.exp(-((_pos[:, 0] / .20) ** 2)) * np.exp(-(((_ay + .66) / .17) ** 2)) * (_az > .05))
groove_w = _splat(np.exp(-(((_ax - .135) / .045) ** 2)) * np.exp(-(((_ay + .20) / .13) ** 2)) * (_az > .35), blur=7)
# --- v5.71 bake v7: transition band (alar groove -> nostril rim -> philtrum)
# was the flattest area on screen (philtrum normalXY std 2.57/2.24, nostril
# rim 5.67/2.71 measured on v5.70 maps) while blackheads sit right above it.
nostril_w = _splat(np.exp(-(((_ax - .075) / .035) ** 2)) * np.exp(-(((_ay + .30) / .07) ** 2)) * (_az > .30), blur=5)
philtrum_w = _splat(np.exp(-((_pos[:, 0] / .075) ** 2)) * np.exp(-(((_ay + .44) / .09) ** 2)) * (_az > .25), blur=6)
_phil_groove = _splat(np.exp(-((_pos[:, 0] / .016) ** 2)) * np.exp(-(((_ay + .44) / .085) ** 2)) * (_az > .25), blur=3)
_phil_ridge = _splat(np.exp(-(((_ax - .038) / .014) ** 2)) * np.exp(-(((_ay + .44) / .085) ** 2)) * (_az > .25), blur=3)
# --- v5.70 bake v6: forehead CENTER was still smooth on a 390px screen
# (shot hpAbsMean 1.87 vs cheek .82 is mostly lighting gradient; centre
# washed out by uniform oil sheen). Geometry-defined centre weight +
# horizontal crease bands at fixed local-y levels, so lines follow the
# skull regardless of UV distortion. Blur small (3) or bands dissolve.
fc_w = _splat(np.exp(-((_pos[:, 0] / .19) ** 2)) * np.exp(-(((_ay - .52) / .20) ** 2)) * (_az > .30))
_crease_raw = np.zeros_like(_ay)
_ridge_raw = np.zeros_like(_ay)
for _y0, _amp in [(.40, .55), (.48, .85), (.56, 1.0), (.64, .7)]:
    _env = np.exp(-((_pos[:, 0] / .24) ** 2)) * (_az > .30)
    _crease_raw += _amp * np.exp(-(((_ay - _y0) / .014) ** 2)) * _env
    _ridge_raw += _amp * np.exp(-(((_ay - (_y0 - .028)) / .016) ** 2)) * _env
crease_w = _splat(np.clip(_crease_raw, 0, 1), blur=3)
ridge_w = _splat(np.clip(_ridge_raw, 0, 1), blur=3)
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
        rad = rng.uniform(0.8, 2.3) * (1 + .4 * _fc); depth = rng.uniform(0.62, 1.3) * (1 + .5 * _fc)  # v5.70 centre pores read at 390px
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
h -= crease_w * .30 * mask
h += ridge_w * .07 * mask
# v5.71 transition-band relief after ptp (same lesson as creases):
# groove/nostril pocket sinks, philtrum centre groove + twin columns rise.
h -= groove_w * .15 * mask
h -= nostril_w * .19 * mask
h -= _phil_groove * .13 * mask
h += _phil_ridge * .055 * mask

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
# v5.69 finer blotch (320) no blocky cheek patches; v5.67 cheek tone (finer blotch scale) + alar groove shadow layering
blotch2 = np.asarray(Image.fromarray(
    (rng.random((320, 320)) * 255).astype(np.uint8)).resize((S, S), Image.BICUBIC)
    .filter(ImageFilter.GaussianBlur(5))).astype(np.float32) / 255.0 - 0.5
out[..., 0] += blotch2 * 21 * cheek_w; out[..., 1] += blotch2 * 8 * cheek_w
out[..., 2] -= blotch2 * 9 * cheek_w
out[..., 0] += np.clip(blotch2, 0, 1) * 12 * cheek_w  # cheek flush patches
out[..., 0] += blotch2 * 22 * fore_w; out[..., 1] += blotch2 * 7 * fore_w; out[..., 2] -= blotch2 * 6 * fore_w  # v5.69 forehead tone uneven, screen-scale
blotch3 = np.asarray(Image.fromarray(
    (rng.random((180, 180)) * 255).astype(np.uint8)).resize((S, S), Image.BICUBIC)
    .filter(ImageFilter.GaussianBlur(7))).astype(np.float32) / 255.0 - 0.5
out[..., 0] += blotch3 * 30 * fc_w; out[..., 1] += blotch3 * 11 * fc_w; out[..., 2] -= blotch3 * 8 * fc_w  # v5.70 centre medium-scale tone
out[..., 0] -= fc_w * 6; out[..., 1] -= fc_w * 7; out[..., 2] -= fc_w * 6  # de-wash centre (uniform sheen bleached it)
out[..., 0] -= crease_w * 17; out[..., 1] -= crease_w * 14; out[..., 2] -= crease_w * 10  # crease shadow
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
pitw = pit * (1 + 0.9 * tz + 0.7 * cheek_w + 1.0 * fore_w + 1.3 * fc_w + 0.4 * chin_w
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
rough -= oil*55*mask; rough -= pit*8; rough += np.clip(blotch*2,0,1)*26*mask
rough -= tz*62          # v5.66 oily T-zone sheen pool (nose/bridge glossier)
rough += (1-tz)*14*mask  # cheeks comparatively matte -> oil distribution reads
rough -= fore_w*44; rough += np.clip(blotch2*2,0,1)*18*fore_w  # v5.70 less uniform sheen (was washing centre flat)
rough -= np.clip(-blotch3*2,0,1)*58*fc_w; rough += np.clip(blotch3*2,0,1)*46*fc_w  # v5.70 centre oil pools vs matte patches = readable sheen contrast
rough += crease_w*22  # creases matte, shadow reads
rough += cheek_w*7; rough -= np.clip(-blotch2*2,0,1)*16*cheek_w  # cheek matte + patchy sheen
rough -= chin_w*14        # chin sebum
rough += groove_w*38      # groove crease stays matte (shadow reads deeper)
rough += nostril_w*30     # v5.71 nostril pocket matte, shadow holds
rough -= philtrum_w*16    # v5.71 philtrum slight sebum sheen vs groove
rough = np.asarray(Image.fromarray(np.clip(rough,40,235).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5))).astype(np.float32)
rmap = np.stack([rough,rough,rough],axis=2)
Image.fromarray(rmap.astype(np.uint8)).save('skin-face-rough.jpg', quality=90)
_diff_img = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
_diff_img = _diff_img.filter(ImageFilter.UnsharpMask(radius=2, percent=68, threshold=2))
_diff_img.save('skin-face-diffuse.jpg', quality=92)

# --- normal: perturb original tangent-space normal by pore gradient (skin only)
gy, gx = np.gradient(h)
n = norm / 127.5 - 1.0
_nstr = np.clip(2.55 + 1.55 * tz + 0.55 * cheek_w + 0.8 * fore_w + 1.5 * fc_w + 0.35 * chin_w
                + 1.5 * groove_w + 1.7 * nostril_w + 1.9 * philtrum_w, 0, 4.4) * mask  # v5.71 transition relief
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
