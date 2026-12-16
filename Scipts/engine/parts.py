"""Printed parts shared by several families: credits, taglines, chips, barcodes, codes, studio marks, hero windows, grounds.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import random, os, re, zlib
import numpy as np, cv2
from PIL import Image, ImageFilter
import logo_engine as LG
import vhs_scan as VS
import constraints as CN
from engine.state import ASSETS, FOCUS, LAYOUT
from engine.base import ImageDraw, W, H, RES_DIR, yy, xx, CREAM, BLACK, GREY, SUBJECT_ON, FOCUS_ON
from engine.family_tables import FRAME_BY_FAMILY, SPINE_TYPESET_FAMS
from engine.draw import font, lum, spaced, swidth, fit_font, NAME_SUFFIX, fit_name, ellipsize, hsv_to_rgb, subject_edges
from engine.fit import MAX_EXT, edge_energy, extend_art
from engine.focus import _po, note, title_free, focus_prot, _area, _ov, _cut, title_clip_risk, note_map, prot_win, PRINT, reg, stamp, legible_halo
from engine.art_look import ink_treat
from engine.spine import _logo_keyline, glyph_mark

def put_logo(ink, lg, cx, cy, **kw):
    """LG.composite through the constraint layer (one logo / title per panel, margin clamp, registered as a protected print).  False when it was a repeat"""
    g = CN.gate((cx - lg.width / 2, cy - lg.height / 2, cx + lg.width / 2, cy + lg.height / 2), kind='logo', panel='face' if cx >= CN.GEO.spine_x1 else 'spine') if CN.canvas_scale(ink) else (0., 0.)
    if g is None: return False
    kw = _logo_keyline(ink, lg, cx + g[0], cy + g[1], kw)
    LG.composite(ink, lg, cx + g[0], cy + g[1], **kw); LAYOUT.setdefault('logo_used', []).append('face' if cx >= CN.GEO.spine_x1 else 'spine'); return True      # (the sidecar reports which panels printed the real logo)

# ---------------------------------------------------------------- ink sheet
def vtext(d_img, text, f, fill, cx, cy, down=True, sp=0):
    tw = int(swidth(text, f, sp)) + 8; th = f.size + 24
    t = Image.new('RGBA', (tw, th), (0, 0, 0, 0)); spaced(ImageDraw.Draw(t), (4, th // 2), text, f, fill + (255,), sp)
    t = t.rotate(-90 if down else 90, expand=True)
    if CN.canvas_scale(d_img):
        g_ = CN.gate((cx - f.size * .375, cy - (tw - 8) / 2, cx + f.size * .375, cy + (tw - 8) / 2), text, size=f.size)               # vertical run: ~cap height wide, as long as the text
        if g_ is None: return
        cx += g_[0]; cy += g_[1]
    bb_ = t.split()[3].getbbox()
    ox_ = (t.width - (bb_[0] + bb_[2])) / 2 if bb_ and isinstance(d_img, Image.Image) and cx < 130 and d_img.size == (W, H) else 0.             # spine type: centre the INK (caps sit off the font's em-middle), not the line box
    px_, py_ = int(cx - t.width / 2 + ox_), int(cy - t.height / 2)
    if isinstance(d_img, Image.Image) and cx < 130 and d_img.size == (W, H):                                  # spine type: same contrast guard as the spine logos
        rgb_ = legible_halo(d_img, t.convert('RGB'), t.split()[3], px_, py_); t = Image.merge('RGBA', (*rgb_.split(), t.split()[3]))
    if isinstance(d_img, Image.Image) and cx < 130 and d_img.size == (W, H) and text.upper().strip() == ASSETS.get('_title', ''): reg_spine_title(t, px_, py_)
    d_img.paste(t, (px_, py_), t)

def reg_spine_title(t, px, py):
    """round 7 (owner): a typeset spine title (rotated RGBA `t` pasted at px, py) gets the same final-picture legibility check the logo does (spine_logo_fix): the colourway re-ink / sun fade left it pale on pale or dark on dark (Gigposter, Grindhouse, Typecard, Bars)"""
    if 'spine_logo' in LAYOUT: return
    m_ = np.asarray(t.split()[3], np.float32) / 255; ys_, xs_ = np.nonzero(m_ > .05)
    if len(xs_): LAYOUT['spine_logo'] = (px + int(xs_.min()), py + int(ys_.min()), m_[ys_.min():ys_.max() + 1, xs_.min():xs_.max() + 1]); LAYOUT['spine_logo_kind'] = 'title'

def initials(title): return ''.join(w[0] for w in re.findall(r'[A-Za-z0-9]+', title)[:2]).upper() or 'V'
def fit_dev_short(dev, n=18):
    """a developer name short enough for a handwritten tape label: corporate suffixes then trailing words dropped, never cut mid-word"""
    w_ = dev.split()
    while len(w_) > 1 and (len(' '.join(w_)) > n or w_[-1].lower().strip('.,') in NAME_SUFFIX): w_ = w_[:-1]
    return ' '.join(w_)[:n]

def smart_title(t):
    """str.title() that keeps roman numerals and digit words intact (II stays II, 3D stays 3D)"""
    return ' '.join(w.upper() if re.fullmatch(r'[IVXivx]{2,5}[:,.!?]*', w) or any(c.isdigit() for c in w) else w.title() for w in t.split(' '))
def catno(m): return m.catno or initials(m.title) + '-001'
def an(name):
    """round 12 (de-slop): the right article for a printed company name: 'AN ATLUS PRODUCTION', 'A VALVE PRODUCTION' (it printed 'A ATLUS', 'A ASKIISOFT', 'A ARSI')"""
    w = (name or '').strip().upper().lstrip('"\'(')
    if not w: return 'A'
    if w.startswith(('UN', 'UM', 'UP')) and not w.startswith(('UNI', 'UNITY', 'UNREAL')): return 'AN'
    if w[0] in 'AEIO' or w.startswith(('HONEST', 'HOUR')): return 'AN'
    return 'A'

def letters_alpha(logo):
    """LT82: alpha of a logo for a ONE-INK print. A logo drawn as bright lettering on a big extruded shadow (Team Fortress 2: white letters, orange extrusion) printed as one flat blob when its whole alpha was flooded with the ink. When the logo has two clear tone clusters (Otsu on luma inside the alpha) and the bright one is a plausible lettering share (18-72 % of the ink area), the lettering alone is returned, with the extrusion at a faint .28 so it keeps a little depth; else the plain alpha."""
    a = np.asarray(logo.split()[3], np.float32) / 255
    if LG.logo_stats(logo)['tone_sd'] < .2: return a
    rgb = np.asarray(logo.convert('RGB'), np.float32); lu = (rgb @ np.array([.299, .587, .114], np.float32)).astype(np.uint8); ink = a > .5
    if ink.sum() < 200: return a
    t, _ = cv2.threshold(lu[ink].reshape(-1, 1), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU); br = ink & (lu > t); share = br.sum() / ink.sum()
    if not (.18 <= share <= .72) or float(lu[br].mean() - lu[ink & ~br].mean()) < 50: return a
    soft = cv2.GaussianBlur(br.astype(np.float32), (0, 0), 1.0); return np.clip(np.maximum(soft, .28 * a * (1 - soft)), 0, 1) * (a > .02)

def credit(m, max_w, hi=15, lo=10, sp=2):
    """'PUBLISHER PRESENTS . A DEV PRODUCTION' that always fits: falls back to dev-only, then ellipsis. returns (text, font)"""
    d_ = m.dev.upper()
    if not d_ and not m.publisher: return '', fit_font('med', 'X', max_w, hi + 1, lo + 1, sp)[0]      # LT76: no studio, no credit line (it printed 'A  PRODUCTION')
    cands = ([f'{m.publisher.upper()} PRESENTS  \u00b7  {an(d_)} {d_} PRODUCTION'] if m.publisher else []) + [f'{an(d_)} {d_} PRODUCTION', f'{d_} PRESENTS', d_]
    LAYOUT['credit_printed'] = True      # LT81: the credits label is not drawn a second time on a face that prints its own credit line
    for t in cands:
        f, ok = fit_font('med', t, max_w, hi + 1, lo + 1, sp)                                               # round 10 (owner): the credit lines read a hair small; +1 px, no more
        if ok: return t, f
    return ellipsize(cands[-1], f, max_w, sp), f

def spine_classic(ink, d, m, st, pal):
    d.rectangle([0, 0, 115, H], fill=BLACK); d.rectangle([111, 0, 114, H], fill=(44, 44, 46))
    LAYOUT['vhs_rect'] = (20, 24, 96, 70); d.rounded_rectangle([20, 24, 96, 70], 6, outline=CREAM, width=2); spaced(d, (58, 48), 'VHS', font('bebas', 40), CREAM, 2, 'm')
    spaced(d, (58, 94), 'HI-FI', font('semi', 20), CREAM, 2, 'm'); spaced(d, (58, 114), 'STEREO', font('semi', 20), (235, 120, 150), 2, 'm')
    for i, c in enumerate([(70, 160, 80), (232, 190, 60), (214, 60, 60)]): d.rectangle([20, 134 + i * 8, 96, 139 + i * 8], fill=c)
    vspine_text(ink, m.title, 'bebas', 70, 26, CREAM, 58, 440, 500, 0)
    ini = initials(m.title); d.ellipse([40, 716, 76, 752], outline=CREAM, width=2); d.text((58, 735), ini, font=font('semi', 18), fill=CREAM, anchor='mm')
    d.text((58, 782), 'DEVELOPER', font=font('med', 11), fill=GREY, anchor='mm')
    f, T_ = fit_name('semi', m.dev.upper(), 90, 14, 9); d.text((58, 798), T_, font=f, fill=CREAM, anchor='mm')
    d.text((58, 836), str(m.year), font=font('bebas', 30), fill=CREAM, anchor='mm')
    d.rectangle([16, 856, 100, 884], outline=CREAM, width=2); d.text((58, 870), catno(m), font=font('med', 14), fill=CREAM, anchor='mm')

def tags_fit(m, f, max_w, sp=3, sep=' / '):
    """the tag list set in font `f`: as many WHOLE tags as fit (never cut mid-word with an ellipsis, unless even the first tag is too long)"""
    tags = [t.upper() for t in m.tags if t] or ['VHS']
    for k in range(len(tags), 0, -1):
        s_ = sep.join(tags[:k])
        if swidth(s_, f, sp) <= max_w: return s_
    return ellipsize(tags[0], f, max_w, sp)

def tagtxt(m, s_, f, max_w, sp=3):
    """tagline text `s_` (as returned by tagline()) set in font f within max_w: a tag list drops whole tags, a slogan is ellipsized"""
    if m.tags and not (m.slogan and s_.strip().upper() == m.slogan.strip().upper()): return tags_fit(m, f, max_w, sp, ' · ')
    return ell(s_.replace('//', '·'), f, max_w, sp)

def tagline(m, max_w, hi=36, lo=20):
    if m.slogan and zlib.crc32((m.title + 'tl').encode()) % 3 != 0:            # a real tagline (curated / store line) beats a tag list on ~2 of 3 covers
        f, ok = fit_font('bebas', m.slogan.upper(), max_w, hi, lo, 3)
        if ok: return m.slogan.upper(), f
    tags = [t.upper() for t in m.tags if t] or ['VHS']
    for k in range(len(tags), 0, -1):
        s = ' // '.join(tags[:k]); f, ok = fit_font('bebas', s, max_w, hi, lo, 3)
        if ok: return s, f
    for t in sorted(tags, key=len):                                                                       # round 12: the shortest whole tag that fits beats a cut-off long one
        f, ok = fit_font('bebas', t, max_w, hi, lo, 3)
        if ok: return t, f
    f = font('bebas', lo); return ellipsize(tags[0], f, max_w, 3), f

def starburst(text, col, size=92, pts=16, rot=-12):
    """printed badge (ink layer). returns RGBA"""
    S = size * 2; im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = S / 2
    poly = [(c + (c * (.97 if i % 2 == 0 else .80)) * np.cos(np.pi * i / pts), c + (c * (.97 if i % 2 == 0 else .80)) * np.sin(np.pi * i / pts)) for i in range(pts * 2)]
    d.polygon(poly, fill=col + (255,)); d.ellipse([S * .12, S * .12, S * .88, S * .88], outline=(24, 22, 20, 255), width=3)
    words = text.upper().split(); lines = [' '.join(words[:len(words) // 2 + len(words) % 2]), ' '.join(words[len(words) // 2 + len(words) % 2:])] if len(words) > 1 else [text.upper()]
    lines = [l for l in lines if l]
    for i, l in enumerate(lines):
        f, _ = fit_font('bebas', l, S * .62, 56, 12); d.text((c, c + (i - (len(lines) - 1) / 2) * f.size * .9), l, font=f, fill=(24, 22, 20, 255), anchor='mm')
    return im.resize((size, size), Image.LANCZOS).rotate(rot, expand=True, resample=Image.BICUBIC)
def eff_frame(st): return FRAME_BY_FAMILY.get(st.family, st.frame)

def one_colour_ink(h):
    """bright single print colour that contrasts with art hue h (deg): yellow for most, red-orange for gold, mint for purples"""
    if h < 35 or h >= 330: return (246, 214, 20)
    if h < 75: return (240, 86, 58)
    if h < 170: return (250, 196, 36)
    if h < 265: return (248, 214, 24)
    return (96, 236, 206)

def find_logo(art):
    """white wordmark/logo sitting in the top or bottom third of a capsule. returns dict(box, alpha, where) or None. conservative on purpose."""
    s_ = 300 / art.width; sm = np.asarray(art.convert('RGB').resize((300, max(1, int(art.height * s_))), Image.BILINEAR), np.float32) / 255
    mx, mn = sm.max(2), sm.min(2); sat = (mx - mn) / (mx + 1e-6); white = ((mn > .78) & (sat < .20)).astype(np.uint8); hh = sm.shape[0]
    if white.mean() > .25: return None
    nl, lab, stt, _ = cv2.connectedComponentsWithStats(cv2.dilate(white, np.ones((9, 19), np.uint8))); best = None
    for i in range(1, nl):
        x, y, w, h, ar = stt[i]
        if w < 300 * .28 or h < 12 or w / h < 1.8 or h > .26 * hh: continue
        cy = (y + h / 2) / hh
        if not (cy < .38 or cy > .66) or not .10 < white[y:y + h, x:x + w].mean() < .75: continue
        if best is None or w * h > best[2] * best[3]: best = (x, y, w, h)
    if best is None: return None
    x, y, w, h = best; pad = 6; k = art.width / 300
    x0, y0, x1, y1 = [int(v * k) for v in (max(0, x - pad), max(0, y - pad), min(300, x + w + pad), min(hh, y + h + pad))]
    full = np.asarray(art.convert('RGB'), np.float32) / 255; c = full[y0:y1, x0:x1]; mn = c.min(2); sat = (c.max(2) - mn) / (c.max(2) + 1e-6)
    strict = ((mn > .82) & (sat < .2)).astype(np.uint8); ring = np.concatenate([full[max(0, y0 - 14):y0, x0:x1].reshape(-1, 3), full[y1:y1 + 14, x0:x1].reshape(-1, 3)])
    ncomp = sum(1 for q in cv2.connectedComponentsWithStats(strict)[2][1:] if q[4] > 20)
    if not .08 < strict.mean() < .5 or ncomp < 3 or (len(ring) and ring.mean() > .45): return None                      # must be legible light type on a darker ground
    al = np.clip((mn - .60) / .28, 0, 1) * np.clip(1 - sat * 3., 0, 1)
    return dict(box=(x0, y0, x1, y1), alpha=al.astype(np.float32), where='top' if (y + h / 2) / hh < .5 else 'bottom')

def crop_window(art, y0, y1, asp):
    """crop of art rows y0..y1 to aspect asp (w/h), panned onto the most salient columns/rows. no scaling here, no warp."""
    a = art.crop((0, y0, art.width, y1)); w, h = a.size
    cw, ch = (int(h * asp), h) if w / h > asp else (w, int(w / asp))
    g = cv2.GaussianBlur(cv2.cvtColor(np.asarray(a.convert('RGB')), cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 2)
    sal = cv2.GaussianBlur(np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1)) + .6 * np.abs(g - g.mean()), (0, 0), 9)
    def pan(prof, win):
        if win >= len(prof): return 0
        cs = np.concatenate([[0], np.cumsum(prof)]); sc = cs[win:] - cs[:-win]; ctr = 1 - .25 * np.abs(np.linspace(-1, 1, len(sc)))
        return int(np.argmax(sc * ctr))
    fg = FOCUS.get('fg') if FOCUS and art is FOCUS.get('art') else None
    if fg is not None and fg.shape[0] >= y1: sal = sal / (float(sal.max()) + 1e-6) + 2.2 * cv2.GaussianBlur(fg[y0:y1], (0, 0), 9)      # subject mass from the depth map outweighs plain texture
    ox = pan(sal.sum(0), cw); oy = pan(sal.sum(1), ch); pr = [((b[0], b[1] - y0, b[2], b[3] - y0), w_, kd) for b, w_, kd in focus_prot(art)]
    if pr and FOCUS_ON and (w > cw or h > ch): ox, oy = pan_protect(sal, cw, ch, ox, oy, pr)
    note_map('crop', asp, pr, src=(ox, oy, cw, ch))
    return a.crop((ox, oy, ox + cw, oy + ch))

def pan_protect(sal, cw, ch, ox0, oy0, prot):
    """re-pick the crop offset: saliency inside the window (as before) minus a heavy price for cutting / losing a face or baked title"""
    h, w = sal.shape; ii = cv2.integral(sal.astype(np.float64)); xs = sorted(set(range(0, w - cw + 1, max(2, (w - cw) // 40 or 1))) | {ox0, w - cw}); ys = sorted(set(range(0, h - ch + 1, max(2, (h - ch) // 40 or 1))) | {oy0, h - ch})
    S = lambda x, y: ii[y + ch, x + cw] - ii[y, x + cw] - ii[y + ch, x] + ii[y, x]; smax = max(S(x, y) for x in xs for y in ys) or 1.; best, pos = -1e9, (ox0, oy0)
    for x in xs:
        for y in ys:
            win = (x, y, x + cw, y + ch); ctr = (1 - .25 * abs(2 * x / max(w - cw, 1) - 1)) if w > cw else 1.; ctr *= (1 - .25 * abs(2 * y / max(h - ch, 1) - 1)) if h > ch else 1.
            sc = S(x, y) / smax * ctr - sum(w_ * _cut(b, win) for b, w_, _ in prot) + (.03 if (x, y) == (ox0, oy0) else 0)
            if sc > best: best, pos = sc, (x, y)
    return pos

def wrap2(text, fkey, max_w, hi, lo, sp=0):
    """1 line if it fits at >= lo*1.6, else 2 balanced lines. returns (lines, font)"""
    f, ok = fit_font(fkey, text, max_w, hi, int(lo * 1.6), sp)
    if ok or ' ' not in text: return [text], fit_font(fkey, text, max_w, hi, lo, sp)[0]
    ws = text.split(); best = min(range(1, len(ws)), key=lambda i: abs(len(' '.join(ws[:i])) - len(' '.join(ws[i:]))))
    ls = [' '.join(ws[:best]), ' '.join(ws[best:])]; return ls, fit_font(fkey, max(ls, key=lambda l_: swidth(l_, font(fkey, hi), sp)), max_w, hi, lo, sp)[0]      # LT74: the WIDEST line sets the size (by character count a tie picked the narrower one and a wide face ran off the sleeve)

def barcode(d, x, y, w, h, col, seed):
    rg = np.random.default_rng(seed); cx = x
    while cx < x + w: bw = int(rg.integers(1, 4)); d.rectangle([cx, y, cx + bw - 1, y + h], fill=col); cx += bw + int(rg.integers(1, 4))

def corner_pick(cands, size, ox, oy, bw, bh):
    """a sticker / burst of `size` (w, h) goes to the first candidate centre that does not sit on the picture's baked title or a face; if all do, to the least-covered one. Candidates are in canvas coords, the picture window is bw x bh with its corner at (ox, oy)"""
    pw = prot_win(bw, bh) if FOCUS_ON else []; best = None
    for cx, cy in cands:
        rc = (cx - size[0] / 2, cy - size[1] / 2, cx + size[0] / 2, cy + size[1] / 2); pen = sum(w_ * _ov((r_[0] + ox, r_[1] + oy, r_[2] + ox, r_[3] + oy), rc) / max(_area(rc), 1.) for r_, w_, _k in pw)
        if pen < .03: return (cx, cy)
        if best is None or pen < best[0]: best = (pen, (cx, cy))
    return best[1]

def vhs_box(col):
    """the boxed VHS logo the fan covers print bottom-left of the face"""
    S = 4; im = Image.new('RGBA', (76 * S, 38 * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); d.rounded_rectangle([3 * S, 3 * S, 73 * S, 35 * S], 5 * S, outline=col + (255,), width=3 * S // 2); f, _ = fit_font('bebas', 'VHS', 52 * S, 28 * S, 10); d.text((38 * S, 20 * S), 'VHS', font=f, fill=col + (255,), anchor='mm')
    return im.resize((76, 38), Image.LANCZOS)

def credits_block(m, col):
    """a small condensed credits strip along the foot (real VHS sleeves: 'A ... PRODUCTION', rating, runtime)"""
    S = 3; lines = [t for t in (f"{an(m.dev or m.publisher)} {(m.dev or m.publisher).upper()} PRODUCTION" if (m.dev or m.publisher) else '', f"{(m.publisher or '').upper()} PRESENTS" if m.publisher and m.publisher != m.dev else '', f"RATED {m.rating.upper()}  ·  {m.year}" if m.rating and m.year else (m.year or '')) if t][:2] or ['HI-FI STEREO']
    f = font('semi', 12 * S); im = Image.new('RGBA', (330 * S, (len(lines) * 15 + 6) * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, t in enumerate(lines): spaced(d, (165 * S, (9 + i * 15) * S), ell(t, f, 320 * S, 2), f, col + (255,), 2, 'm')
    return im.resize((330, len(lines) * 15 + 6), Image.LANCZOS)

TAGBAND_LINES = ['BE KIND, REWIND', 'FIRST TIME ON VIDEO', 'NOW ON VIDEO', 'HI-FI STEREO', 'VIDEO CASSETTE']                                  # round 12 (de-slop): only lines a tape sleeve really carries; the invented hype ('THE ONE EVERYONE IS TALKING ABOUT', 'ONE LAST ADVENTURE', 'FROM THE HOME OF GREAT GAMES', 'PLAY IT LOUD' ...) is gone
def tagband(m, col, rr):
    """a slim tagline band across the foot (23% of the fan covers carry one): the store's slogan, else a tag list, else a stock line; dark strip, spaced caps, end ticks"""
    S = 3      # LT72: a tag that IS the printed slogan is not repeated; LT75: fewer tags until the line fits (it was clipped at both ends)
    tg_ = [t_ for t_ in m.tags if t_.strip().upper() != (m.slogan or '').strip().upper()]; use_tags = bool(not m.slogan and tg_ and rr.random() < .6)
    if m.slogan: txt = m.slogan.upper()
    elif use_tags:
        for n_ in (3, 2, 1):
            txt = '  *  '.join(t.upper() for t in tg_[:n_]); f, ok_ = fit_font('semi', txt, 300 * S, 15 * S, 9 * S, 3 * S)
            if ok_: break
    else: txt = rr.choice(TAGBAND_LINES)
    f, _ = fit_font('semi', txt, 300 * S, 15 * S, 9 * S, 3 * S)
    im = Image.new('RGBA', (340 * S, 26 * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); d.rectangle([0, 0, 340 * S, 26 * S], fill=(14, 12, 12, 215)); d.rectangle([0, 0, 340 * S, 2 * S], fill=col + (255,)); d.rectangle([0, 24 * S, 340 * S, 26 * S], fill=col + (255,))
    spaced(d, (170 * S, 13 * S), txt, f, col + (255,), 3 * S, 'm'); im = im.resize((340, 26), Image.LANCZOS); return im

def peak_hue_rgb(ink):
    """the most visible saturated hue of the printed cover (area x saturation x value weighted histogram), as an RGB colour"""
    hsv = cv2.cvtColor(np.asarray(ink.convert('RGB').resize((120, 180))), cv2.COLOR_RGB2HSV).reshape(-1, 3).astype(np.float32); w = (hsv[:, 1] / 255) ** 1.2 * (hsv[:, 2] / 255) * (hsv[:, 1] > 60)
    h_ = np.bincount((hsv[:, 0] // 6).astype(int), weights=w, minlength=30); h_ = np.convolve(np.r_[h_[-1:], h_, h_[:1]], [1, 2, 1], 'valid'); pk = (int(np.argmax(h_)) + .5) * 6
    near = (np.abs(((hsv[:, 0] - pk + 90) % 180) - 90) <= 8) & (w > 0)                                                                       # live test 2026-11-26: the fixed S 200 / V 220 made every retinted sticker neon (a green $19.99 on Project Zomboid's dusk blues); take the cover's OWN saturation / value at that hue, kept print-like
    s_, v_ = (float(np.average(hsv[near, 1], weights=w[near])), float(np.average(hsv[near, 2], weights=w[near]))) if near.sum() > 20 else (200., 220.)
    return tuple(int(x) for x in cv2.cvtColor(np.uint8([[[pk, np.clip(s_, 90, 180), np.clip(v_, 110, 215)]]]), cv2.COLOR_HSV2RGB)[0, 0])

def retint(im, accent, amount=1.):
    """rotate the saturated hues of an RGBA sticker toward the cover's accent hue (neutrals - black, white, grey, cream - stay), so a stock red / navy sticker sits in the cover's palette"""
    a = np.asarray(im.convert('RGBA')).copy(); hsv = cv2.cvtColor(a[..., :3], cv2.COLOR_RGB2HSV).astype(np.float32); w = (a[..., 3] > 60) & (hsv[..., 1] > 95) & (hsv[..., 2] > 50)
    if w.sum() < 30: return im
    ang = hsv[..., 0][w] * 2 * np.pi / 90; dom = (np.degrees(np.arctan2(np.sin(ang).mean(), np.cos(ang).mean())) % 360) / 2          # dominant hue (opencv 0..180)
    cands = []
    for c_ in (accent if isinstance(accent, list) else [accent]):
        hh_ = cv2.cvtColor(np.uint8([[c_]]), cv2.COLOR_RGB2HSV)[0, 0]
        if hh_[1] > 70 and hh_[2] > 60: cands.append((float(hh_[0]), float(hh_[1]), float(hh_[2])))
    if not cands: return im
    near, ts_, tv_ = min(cands, key=lambda t: abs((t[0] - dom + 90) % 180 - 90))
    if abs((near - dom + 90) % 180 - 90) < 22: return im                                     # already in the cover's palette (an orange sticker on orange art): leave it alone
    dh = ((near - dom + 90) % 180 - 90) * amount
    hsv[..., 0] = np.where(w, (hsv[..., 0] + dh) % 180, hsv[..., 0])
    hsv[..., 1] = np.where(w, np.minimum(hsv[..., 1], ts_ + 25), hsv[..., 1]); hsv[..., 2] = np.where(w, np.minimum(hsv[..., 2], tv_ + 25), hsv[..., 2])      # live test 2026-11-26: a stock sticker's own neon saturation stayed after the hue turn; it now takes no more than the cover's own saturation / brightness at that hue
    a[..., :3] = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB); return Image.fromarray(a, 'RGBA')

def wide_art(art, w, h, n, seed):
    """a wide picture (un-letterboxed header image) in a tall window: shown at full width in the middle, the rest is depth-of-field haze grown from its own edges (like Steam's own blurred bars, but graded)"""
    a = art.resize((w, max(1, round(w * art.height / art.width))), Image.LANCZOS); A = np.asarray(a, np.float32) / 255; room = h - A.shape[0]
    if room > 0: top = int(room * .46); A = extend_art(A, top, room - top, seed, ('soft', 'soft'))
    return ink_treat(A[:h], n)

def is_wide(art): return art.height < .8 * art.width

def fit_extend_raw(art, sw, sh_max, seed, max_ext=None):
    """scale to width sw; invent rows (critic-chosen mode per edge) up to MAX_EXT to reach sh_max, else crop bottom-biased. returns UNTREATED float array (sh<=sh_max, sw, 3)"""
    a = art.resize((sw, round(sw * art.height / art.width)), Image.LANCZOS); A = np.asarray(a, np.float32) / 255; ah = A.shape[0]; k = sw / art.width; pr = focus_prot(art); ty = 0
    if ah > sh_max:
        et, eb = edge_energy(A, True), edge_energy(A, False); off = int((ah - sh_max) * np.clip((1 / (et + 2)) / (1 / (et + 2) + 1 / (eb + 2)), .05, .95))   # cut from the quieter edge ...
        if pr and FOCUS_ON:                                                                             # ... unless that slices a face / baked title
            def cost(o_): return abs(o_ - off) / max(ah - sh_max, 1) * .4 + sum(w_ * _cut((b[0] * k, b[1] * k, b[2] * k, b[3] * k), (0, o_, sw, o_ + sh_max)) for b, w_, _ in pr)
            off = min(sorted(set(range(0, ah - sh_max + 1, 2)) | {off}), key=cost)
        A = A[off:off + sh_max]; ty = -off
    elif ah < sh_max:
        room = min(sh_max - ah, int((max_ext or MAX_EXT) * ah)); et, eb = edge_energy(A, True), edge_energy(A, False); top = int(round(room * np.clip((1 / (et + 2)) / (1 / (et + 2) + 1 / (eb + 2)), .12, .88)))
        A = extend_art(A, top, room - top, seed, ('auto', 'auto')); ty = top
    note_map('fit', sw / sh_max, pr, s=k, ty=ty, sw=sw)
    return A

def fit_extend(art, sw, sh_max, n, seed, max_ext=None): return ink_treat(fit_extend_raw(art, sw, sh_max, seed, max_ext), n)

# ---------------------------------------------------------------- shared helpers for graphic families + the unified-wrap family
def ss_layer(fn, k=3):
    """draw anti-aliased vector shapes: fn(draw, k) paints on a (W*k, H*k) RGBA layer (multiply every coordinate by k); returns RGBA at 1x"""
    im = Image.new('RGBA', (W * k, H * k), (0, 0, 0, 0)); fn(ImageDraw.Draw(im), k); bb = im.getbbox(alpha_only=False)
    if bb is None: return Image.new('RGBA', (W, H), (0, 0, 0, 0))
    m = 4 * k; x0, y0, x1, y1 = max(0, bb[0] // k * k - m), max(0, bb[1] // k * k - m), min(W * k, -(-bb[2] // k) * k + m), min(H * k, -(-bb[3] // k) * k + m)           # resize only the drawn area (+ 4px of the 3px LANCZOS support): identical pixels, empty rest stays 0
    out = Image.new('RGBA', (W, H), (0, 0, 0, 0)); out.paste(im.crop((x0, y0, x1, y1)).resize(((x1 - x0) // k, (y1 - y0) // k), Image.LANCZOS), (x0 // k, y0 // k)); return out

def put(ink, layer): ink.paste(layer, (0, 0), layer)

def fit_window(art, w, h, n, seed, strong=False):
    """art -> ink float array exactly (h,w,3). full art when the window is close to 2:3 (small extension / crop), else a saliency-panned crop. never warped."""
    hero = ASSETS.get('hero')
    if hero is not None and LAYOUT.get('own_title') and FOCUS_ON and FOCUS.get('title') and FOCUS.get('art') is art:                          # a baked title still sits on the capsule and this family prints its own: the title-free hero instead
        HA = hero_window(hero, w, h, seed)
        if hero_ok(HA): LAYOUT['hero_used'] = True; return ink_treat(HA, n)
    ah = w * art.height / art.width
    if .72 * h <= ah <= 1.3 * h or (.7 * h <= ah <= 1.3 * h and title_clip_risk(art, w, h)): A = fit_extend(art, w, h, n, seed)
    else:
        asp = w / h; crop = crop_window(art, 0, art.height, asp); A = ink_treat(np.asarray(crop.resize((w, h), Image.LANCZOS), np.float32) / 255, n)
    return A

def paste_arr(ink, A, x, y, mask=None): ink.paste(Image.fromarray((np.clip(A, 0, 1) * 255).astype(np.uint8)), (int(x), int(y)), mask)

def text_shadow(ink, xy, text, f, fill, shadow=(0, 0, 0), blur_r=3, off=(1, 2), alpha=.55, anchor='mm', sp=0, vertical=False):
    """text with a soft drop shadow (legibility over pictures). vertical=True rotates the whole thing 90deg (reads top->bottom)."""
    L = Image.new('RGBA', (int(swidth(text, f, sp)) + 60, f.size + 60), (0, 0, 0, 0)); sh = Image.new('L', L.size, 0); c = (L.width / 2, L.height / 2)
    spaced(ImageDraw.Draw(sh), (c[0] + off[0], c[1] + off[1]), text, f, 255, sp, 'm'); sh = sh.filter(ImageFilter.GaussianBlur(blur_r))
    L.paste(Image.new('RGBA', L.size, shadow + (255,)), (0, 0), sh.point(lambda v: int(v * alpha))); spaced(ImageDraw.Draw(L), c, text, f, fill + (255,), sp, 'm')
    if vertical: L = L.rotate(-90, expand=True)
    if CN.canvas_scale(ink):
        sw_ = swidth(text, f, sp); g_ = CN.gate((xy[0] - f.size * .375, xy[1] - sw_ / 2, xy[0] + f.size * .375, xy[1] + sw_ / 2) if vertical else (xy[0] - sw_ / 2, xy[1] - f.size * .5, xy[0] + sw_ / 2, xy[1] + f.size * .5), text, size=f.size)
        if g_ is None: return
        xy = (xy[0] + g_[0], xy[1] + g_[1])
    ink.paste(L, (int(xy[0] - L.width / 2), int(xy[1] - L.height / 2)), L)

def frosted_spine(S, sigma, target=.30, gain=(.45, 1.7), n=None, seed=1, chroma=0.):
    """turn the art strip under the spine into a frosted-glass panel: blurred, pulled to a mid-dark tone so white type is always legible, soft vertical sheen"""
    S = cv2.GaussianBlur(S, (0, 0), sigma); L = float(S.mean()); g_ = float(np.clip(target / max(L, 1e-3), *gain)); S = S * g_
    if chroma and g_ < 1: gy_ = S.mean(2, keepdims=True); S = gy_ + (S - gy_) * (1 - chroma * (1 - g_)); hv_ = cv2.cvtColor(np.clip(S, 0, 1).astype(np.float32), cv2.COLOR_RGB2HSV); hh_ = hv_[..., 0]; hv_[..., 0] = hh_ - 24. * chroma * (1 - g_) * np.exp(-((hh_ - 62.) / 22.) ** 2); S = cv2.cvtColor(hv_, cv2.COLOR_HSV2RGB)                  # darkened yellow reads olive: its hue drifts back toward gold / ochre as it dims; round 10 (FrostLabel review): a bright saturated strip pulled down to the spine tone turns olive / khaki (Cyberpunk's acid yellow, Cuphead's gold); frost scatters light, so the darker pane carries less chroma
    h, w = S.shape[:2]; yy_ = np.linspace(0, 1, h)[:, None, None]; S = S * (.86 + .26 * np.exp(-((yy_ - .5) / .28) ** 2))      # brighter belt behind the title
    S = S * (.92 + .08 * np.linspace(1, .6, w)[None, :, None]); return np.clip(S, 0, 1)

# ---------------------------------------------------------------- graphic families (inspired by flat 80s/90s VHS sleeve templates): ribbon, bars, grid80, sunset
GROUNDS = {'cream': dict(bg=(234, 224, 192), ink=(12, 14, 20), soft=(120, 112, 92), line=(246, 240, 220)),
           'black': dict(bg=(8, 10, 14), ink=(236, 226, 196), soft=(150, 146, 136), line=(26, 28, 34)),
           'charcoal': dict(bg=(44, 44, 48), ink=(244, 234, 214), soft=(170, 164, 154), line=(54, 54, 58)),
           'paper': dict(bg=(244, 238, 222), ink=(20, 20, 24), soft=(128, 122, 108), line=(255, 252, 240))}
STRIPES = {'rainbow': [(84, 22, 170), (176, 34, 196), (244, 42, 72), (255, 112, 18), (255, 198, 12)],
           'muted': [(70, 82, 112), (82, 104, 154), (106, 126, 174), (144, 154, 144), (194, 184, 86), (230, 180, 46), (242, 124, 54), (242, 74, 94)],
           'sunset': [(250, 216, 142), (238, 134, 62), (178, 62, 52), (124, 22, 70)],
           'cool': [(20, 40, 110), (30, 90, 190), (40, 170, 220), (120, 226, 220), (240, 244, 230)]}

def hsv_hue(rgb): return float(cv2.cvtColor(np.uint8([[rgb]]), cv2.COLOR_RGB2HSV)[0, 0, 0]) * 2

def art_sat(pal):
    """how colourful the artwork is, 0..1 (HSV saturation of its dominant colour)"""
    return float(cv2.cvtColor(np.uint8([[pal['dominant']]]), cv2.COLOR_RGB2HSV)[0, 0, 1]) / 255.

def match_stripes(name, st, pal):
    """B2 (owner 2026-11-29: a full rainbow on neutral / grey art is jarring): when the player did not choose a stripe set and the picture is nearly colourless, the stripes take the picture's own hue family (stripe_set 'art', whose saturation also follows the picture)"""
    return 'art' if (getattr(st, 'stripes', None) is None and name in ('rainbow', 'sunset', 'cool') and art_sat(pal) < .26) else name

def stripe_set(name, pal):
    if name == 'art':
        h = hsv_hue(pal['raw_accent']); k_ = float(np.clip(.5 + 2.0 * art_sat(pal), .5, 1.)); return [hsv_to_rgb((h + o) % 360, s_ * k_, v_) for o, s_, v_ in ((-26, .55, .98), (-13, .76, .96), (0, .88, .90), (13, .92, .74), (26, .86, .52))]          # round 7 (owner): hue-matched to the picture = ONE colour family stepped pale -> deep (it was a full rainbow centred on the hue, which matched nothing)
    return STRIPES[name]

def ell(text, f, max_w, sp=0): return text if swidth(text, f, sp) <= max_w else ellipsize(text, f, max_w, sp)

def vhs_code(m):
    h = zlib.crc32((m.title + 'code').encode()); return ('E', 'T')[h % 2] + '-' + str((120, 160, 180, 240, 300)[(h >> 3) % 5])

def rings_logo(d, k, cx, cy, r, col, w=2.2):
    for dx in (-r * .95, 0, r * .95): d.ellipse([(cx + dx - r) * k, (cy - r) * k, (cx + dx + r) * k, (cy + r) * k], outline=col, width=int(w * k))

def boxed(d, k, box, col, w=2.2, fill=None, rad=5): d.rounded_rectangle([v * k for v in box], rad * k, outline=col, width=int(w * k), fill=fill)

def grid_bg(d, k, x0, y0, x1, y1, step, col, w=1):
    for x in range(int(x0), int(x1) + 1, step): d.line([x * k, y0 * k, x * k, y1 * k], fill=col, width=int(w * k))
    for y in range(int(y0), int(y1) + 1, step): d.line([x0 * k, y * k, x1 * k, y * k], fill=col, width=int(w * k))

def vspine_text(ink, text, key, size_hi, size_lo, color, cx, cy, max_len, sp=0, label_w=None):
    lg = ASSETS.get('logo') if ASSETS.get('_lt') and LAYOUT.get('fam') not in SPINE_TYPESET_FAMS else None          # round 7 (owner, Doom Eternal): a family whose FACE prints a typeset title keeps a typeset spine title (the logo on the spine next to a lettered face was two different titles)
    if lg is not None and text.upper() == ASSETS.get('_title', ''):             # the real logo replaces the typeset spine title
        lg = LG.crisp(lg)
        # 2026-12-16 (census): a family whose printed label is narrower than the 91px widest-label box (frostlabel's paper label is 77px) passes label_w so the logo stays ON the paper instead of spilling onto the frosted spine
        sl, rot = LG.fit_spine(lg, max_len, min(92 if size_hi > 40 else 70, CN.GEO.spine_label_w, label_w or 10 ** 9), force_rot=(LAYOUT.get('fam') == 'frostlabel')); n_pl = LG.PLATES[0]; sl = LG.recolor(sl, color) if ASSETS.get('_mono') and not LG.mixed(sl) else LG.spine_ready(sl, .08 if lum(color) > .4 else .9, color, ground=LG.bg_color(ink, (int(cx - 40), int(cy - max_len / 2), int(cx + 40), int(cy + max_len / 2))))
        stamp(ink, sl.convert('RGB'), (cx - sl.width / 2, cy - sl.height / 2), 'spine logo', sl.split()[3], panel='spine'); LAYOUT['spine_logo_slab'] = LG.has_slab(sl); LAYOUT['spine_logo_plate'] = LG.PLATES[0] != n_pl; return                 # the spine logo is the spine's title: once, inside the 91 px label width
    f, _ = fit_font(key, text, max_len, size_hi, size_lo, sp); vtext(ink, text, f, color, cx, cy, True, sp)

def logo_title(ink, st, x_left, x_right, y_center, max_h, col, bg_lum, mir=False, shadow=0., center=False):
    """real logo instead of the typeset front title (graphic families). Returns True when drawn. center: on the middle of the span instead of its left / right edge"""
    lg = ASSETS.get('logo') if ASSETS.get('_lt') else None
    if lg is None: return False
    lgf = LG.fit_head(lg, x_right - x_left, max_h); lgf = LG.spine_ready(lgf, bg_lum, col); cx = (x_left + x_right) / 2 if center else ((x_right - lgf.width / 2) if mir else (x_left + lgf.width / 2))
    put_logo(ink, lgf, cx, y_center, shadow=shadow, blur=3, off=(2, 3)); return True

def paste_masked(ink, A, x, y, maskfn, k=3):
    """paste float art into a vector-shaped hole: maskfn(draw,k) draws white shape(s) on an L layer sized like the art"""
    h, w = A.shape[:2]; mk = Image.new('L', (w * k, h * k), 0); maskfn(ImageDraw.Draw(mk), k); mk = mk.resize((w, h), Image.LANCZOS); paste_arr(ink, A, x, y, mk)

def title_only_art(art, boxes):
    """is the capsule nothing but its baked title on a flat ground (the art outside the title boxes is almost uniform)?"""
    g = np.asarray(art.convert('L').resize((120, 180)), np.float32) / 255; m = np.ones_like(g, bool); sx, sy = 120 / art.width, 180 / art.height
    for b in boxes: m[max(0, int(b[1] * sy) - 2):int(b[3] * sy) + 3, max(0, int(b[0] * sx) - 2):int(b[2] * sx) + 3] = False
    return bool(m.sum() > 200 and float(g[m].std()) < .05)

def window_art(art, w, h, n, seed):
    """art -> (h,w,3) ink array: full art with invented rows when it nearly fits, saliency-panned crop otherwise"""
    hero = ASSETS.get('hero')
    if hero is not None and (ASSETS.get('_lt') or (LAYOUT.get('own_title') and FOCUS_ON and FOCUS.get('title') and FOCUS.get('art') is art)):            # the real logo (or the family's own typeset title) is printed: use the title-free key art so the name does not appear twice; a capsule whose baked title was NOT painted out counts too
        HA = hero_window(hero, w, h, seed)
        if hero_ok(HA): LAYOUT['hero_used'] = True; return ink_treat(HA, n)
    if is_wide(art): return wide_art(art, w, h, n, seed)
    ah = w * art.height / art.width
    if (.68 * h <= ah <= 1.3 * h and ah <= h * 1.16 + 30) or (.7 * h <= ah <= 1.3 * h and title_clip_risk(art, w, h)): return fit_extend(art, w, h, n, seed, .46)
    return ink_treat(np.asarray(crop_window(art, 0, art.height, w / h).resize((w, h), Image.LANCZOS), np.float32) / 255, n)

def code_chip(d, xy, text, fkey, size, fg, bg, pad=(12, 7), rad=7, outline=None):
    f = font(fkey, size); w = swidth(text, f, 1) + pad[0] * 2; h = size + pad[1] * 2; x, y = xy
    d.rounded_rectangle([x, y, x + w, y + h], rad, fill=bg, outline=outline, width=2 if outline else 0); d.text((x + w / 2, y + h / 2 + 1), text, font=f, fill=fg, anchor='mm'); return w, h
                      # round 8 (owner): a spine mark landed against the bars barcode - it was never in the registry, so nothing kept clear of it

# ---------------------------------------------------------------- template chips (recording-time table, ULTRA COLOR, HQ) + seed sub-variants for the graphic families
def rec_mins(m): return int(re.sub(r'\D', '', m.runtime) or 120)

def rec_table(d, x, y, w, mins, fg, bg, kind='grid', title=True, fk='mont7'):
    """SP / LP / EP recording-time table (x,y = top-left, w wide, ~44 high). kind: grid (outlined cells) | pills (filled SP/LP/EP tabs over plain minutes)"""
    cw = w / 3; vals = [('SP', mins), ('LP', mins * 2), ('EP', mins * 3)]
    if title: spaced(d, (x + w / 2, y - 12), 'RECORDING TIME', font('mont7', 11), fg, 2, 'm')
    if kind == 'grid':
        d.rectangle([x, y, x + w, y + 44], outline=fg, width=2)
        for i, (lab, v_) in enumerate(vals):
            cx = x + cw * (i + .5)
            if i: d.line([x + cw * i, y, x + cw * i, y + 44], fill=fg, width=2)
            d.text((cx, y + 13), lab, font=font(fk, 13), fill=fg, anchor='mm'); fv_, _ = fit_font('mont5', f'{v_} MIN', cw - 10, 12, 8); d.text((cx, y + 31), f'{v_} MIN', font=fv_, fill=fg, anchor='mm')
    else:
        for i, (lab, v_) in enumerate(vals):
            cx = x + cw * (i + .5); d.rounded_rectangle([cx - cw * .38, y, cx + cw * .38, y + 22], 6, fill=fg); d.text((cx, y + 12), lab, font=font('mont9', 13), fill=bg, anchor='mm')
            d.text((cx, y + 35), f'{v_} min', font=font('mont5', 12), fill=fg, anchor='mm')

def ultra_chip(ink, x, y, w, h, cols, text='ULTRA COLOR', ink_col=(20, 18, 24)):
    """gradient chip (stripe colours left->right, soft) with dark condensed text"""
    g = np.zeros((h, w, 3), np.float32); cs = np.array(cols, np.float32); t = np.linspace(0, len(cs) - 1, w)
    for c in range(3): g[..., c] = np.interp(t, np.arange(len(cs)), cs[:, c])[None, :]
    mk = Image.new('L', (w * 3, h * 3), 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, w * 3 - 1, h * 3 - 1], 6 * 3, fill=255); mk = mk.resize((w, h), Image.LANCZOS)
    ink.paste(Image.fromarray(g.astype(np.uint8)), (int(x), int(y)), mk); d = ImageDraw.Draw(ink); f, _ = fit_font('mont9', text, w - 12, h - 8, 8, 1); spaced(d, (x + w / 2, y + h / 2 + 1), text, f, ink_col, 1, 'm')

def hq_chip(d, x, y, fg, bg, w=74, h=38):
    """HQ in notched-corner brackets + HIGH QUALITY caption"""
    d.rectangle([x, y, x + w, y + h], fill=bg, outline=fg, width=3)
    for cx_, cy_ in ((x, y), (x + w, y), (x, y + h), (x + w, y + h)): d.rectangle([cx_ - 4, cy_ - 4, cx_ + 4, cy_ + 4], fill=bg)
    d.text((x + w / 2, y + h * .42), 'HQ', font=font('mont9', int(h * .62)), fill=fg, anchor='mm'); d.text((x + w / 2, y + h * .86), 'HIGH QUALITY', font=font('mont7', 8), fill=fg, anchor='mm')

# ---- layout flags: every graphic family can be mirrored (title/art side swapped) and can run in 'full' mode (the picture dominates the whole sleeve)
def layout_flags(st, r, p_mirror=.38, p_full=.60):
    mir = _po(st.mirror, r.random() < p_mirror)
    full = (st.layout == 'full') if st.layout else (False if st.layout == 'frame' else r.random() < p_full)
    return bool(mir), bool(full)

def darken_rows(A, y0, y1, k0=1., k1=.4):
    """multiply rows y0..y1 of A by a gradient k0 -> k1 (legibility under overlaid type)"""
    A = A.copy(); y0, y1 = max(0, y0), min(A.shape[0], y1)
    if y1 > y0: A[y0:y1] *= np.linspace(k0, k1, y1 - y0)[:, None, None].astype(np.float32)
    return A

def darken_rows_to(A, y0, y1, k1=.42, goal=.22, floor=.12):
    """darken_rows, but the foot strip is taken down only as far as needed for light type to read: the picture ends up at luminance `goal` (0..1) 40 px above the bottom edge, where the small line sits, or darker than k1 asks for (LT20: a snow-white picture kept a pale-grey foot, so the thin subtitle vanished)"""
    z = 255. if float(A.max()) > 1.5 else 1.; yb = min(y1, A.shape[0]); lm = float(A[max(0, yb - 100):yb].mean()) / z; n = max(1, yb - y0)
    need = goal / lm if lm > 1e-3 else k1; k = 1. - (1. - need) / max(.2, 1. - 40. / n)
    return darken_rows(A, y0, y1, 1., max(floor, min(k1, k)))

# ---------------------------------------------------------------- collector family (the dominant look in the user's 55 reference covers) + font bank by mood
# ASSETS (per-render logo / hero, set by render) lives in engine/state.py

MOODS = {   # tag -> mood
    'fantasy': {'rpg', 'souls-like', 'dark fantasy', 'fantasy', 'medieval', 'jrpg', 'magic', 'hack and slash', 'metroidvania', 'roguelike', 'roguelite', 'action roguelike', 'deckbuilding'},
    'military': {'fps', 'shooter', 'war', 'military', 'tactical', 'third-person shooter', 'extraction shooter', 'realistic', 'world war i', 'world war ii', 'stealth'},
    'tech': {'sci-fi', 'space', 'cyberpunk', 'futuristic', 'robots', 'mechs', 'aliens', 'physics', 'simulation', 'automobile sim'},
    'horror': {'horror', 'survival horror', 'psychological horror', 'zombies', 'gore', 'dark'},
    'cozy': {'cute', 'cozy', 'family friendly', 'farming sim', 'life sim', 'casual', 'colorful', 'cartoon', 'relaxing'}}
MOOD_FONTS = {'fantasy': ('serif', 'serif'), 'military': ('osw', 'osw'), 'tech': ('rajd', 'orb'), 'horror': ('type', 'type'), 'cozy': ('lilita', 'lilita'), 'plain': ('semi', 'bebas')}

def mood_of(m):
    tags = {t.lower() for t in tuple(m.all_tags) + tuple(m.tags)}; best, bs = 'plain', 0
    for k, s in MOODS.items():
        n_ = len(tags & s)
        if n_ > bs: best, bs = k, n_
    return best

def studio_slug(name): return re.sub(r'[^a-z0-9]+', '-', (name or '').lower()).strip('-')

def studio_asset(m):
    """optional real studio logo: Resources/studios/<slug>.png (developer, then publisher). The plugin / user can drop files there; nothing on Steam's CDN carries studio logos."""
    for nm in (m.dev, m.publisher):
        p = os.path.join(RES_DIR, 'studios', studio_slug(nm) + '.png')
        if nm and os.path.exists(p): return LG.load_logo(p)
    return None

def studio_roundel(av, size, ring=(236, 228, 206)):
    """the studio's Steam avatar (square jpg, usually its logo mark) as a round badge with a thin ring. returns RGBA"""
    S = size * 3; im = av.convert('RGB').resize((S, S), Image.LANCZOS); mk = Image.new('L', (S, S), 0); ImageDraw.Draw(mk).ellipse([0, 0, S - 1, S - 1], fill=255); o = im.convert('RGBA'); o.putalpha(mk)
    d = ImageDraw.Draw(o); d.ellipse([2, 2, S - 3, S - 3], outline=ring + (255,), width=max(3, S // 28)); return o.resize((size, size), Image.LANCZOS)

def studio_mark(m, col, max_w, max_h, bg_lum=.1, style=None):
    """the studio / publisher as a small print mark. A real logo when one is known (ASSETS['studio_logo'] or Resources/studios), else a typeset wordmark (font by mood) in one of three
    treatments: plain | bar (rules above and below) | box. returns RGBA"""
    lg = ASSETS.get('studio_logo') or studio_asset(m)
    if lg is not None: return LG.spine_ready(LG.fit(lg, max_w, max_h), bg_lum, col)
    av = ASSETS.get('studio_avatar')
    if av is not None and style != 'text': return studio_roundel(av, int(min(max_w, max_h)), col)           # Steam's own avatar for the studio (no logo file supplied)
    name = (m.dev or m.publisher or '').upper()
    if not name: return Image.new('RGBA', (2, 2), (0, 0, 0, 0))
    fsub, fbig = MOOD_FONTS[mood_of(m)]; fk = fbig if fbig in ('serif', 'osw', 'rajd', 'black', 'bebas') else 'semi'; style = style or ('plain', 'bar', 'box')[zlib.crc32(name.encode()) % 3]
    pad = 8 if style == 'box' else 0; ls, f = wrap2(name, fk, max_w - 2 * pad - 4, min(34, max_h - 14), 9, 1); lh = int(f.size * 1.05); w_ = int(max(swidth(l, f, 1) for l in ls)) + 2 * pad + 4; h_ = lh * len(ls) + 2 * pad + (10 if style == 'bar' else 4)
    im = Image.new('RGBA', (w_, h_), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, l in enumerate(ls): spaced(d, (w_ / 2, pad + (5 if style == 'bar' else 2) + lh * i + lh / 2), l, f, col + (255,), 1, 'm')
    if style == 'bar': d.line([0, 1, w_, 1], fill=col + (255,), width=2); d.line([0, h_ - 2, w_, h_ - 2], fill=col + (255,), width=2)
    if style == 'box': d.rounded_rectangle([0, 0, w_ - 1, h_ - 1], 5, outline=col + (255,), width=2)
    return LG.fit(im, max_w, max_h, allow_up=False)

def hero_window(hero, w, h, seed=0, focus=None):
    """wide key-art -> exactly (w,h): saliency-panned crop of the right aspect, never warped"""
    n0_ = len(FOCUS['maps']) if FOCUS else 0
    def _ret(ox_, cw__):                                                                     # every early return must still tell the placement maps where the crop sits (logo / sticker avoidance)
        if FOCUS: del FOCUS['maps'][n0_:]                                                      # drop the saliency crop's own (now unused) map
        ch__ = hero.height; pr_ = [(b_, w_, kd_) for b_, w_, kd_ in focus_prot(hero)]; note_map('crop', w / h, pr_, src=(ox_, 0, cw__, ch__))
        return np.asarray(hero.crop((ox_, 0, ox_ + cw__, ch__)).resize((w, h), Image.LANCZOS), np.float32) / 255
    crop = crop_window(hero, 0, hero.height, w / h)
    if FOCUS_ON and hero.width / hero.height > 1.5:                                          # faces first: centre the window on the characters (never slice a face at the edge)
        try:
            fb = [f_[:4] for f_ in VS.faces(np.asarray(hero.convert('RGB')))]
            if fb:
                ch_ = hero.height; cw_ = int(round(ch_ * w / h)); wts = np.array([(b[2] - b[0]) * (b[3] - b[1]) for b in fb], np.float32); cx_ = float(np.average([(b[0] + b[2]) / 2 for b in fb], weights=wts))
                best_ = None
                for ox_ in range(0, max(1, hero.width - cw_ + 1), max(6, hero.width // 240)):                              # most face area fully inside, partly-cut faces penalised, ties -> nearest the faces' centre
                    sc_ = 0.
                    for b, ar_ in zip(fb, wts):
                        inter = max(0., min(b[2], ox_ + cw_) - max(b[0], ox_)) / max(1., b[2] - b[0])
                        sc_ += ar_ * (1. if inter > .97 else -.6 * (inter > .05) * (1 - inter))
                    sc_ = sc_ / float(wts.sum()) - .0004 * abs((ox_ + cw_ / 2) - cx_) / max(1, cw_) * 100
                    if best_ is None or sc_ > best_[0]: best_ = (sc_, ox_)
                ox = best_[1]
                return _ret(ox, cw_)
        except Exception: pass
    if SUBJECT_ON and hero.width / hero.height > 1.5:                                         # wide key art -> portrait window: pan so the subject mass is inside and NOT sliced by the left / right edge
        try:
            import vhs_models as VM; sa = VM.subject_alpha(np.asarray(hero.convert('RGB')))
            if sa is not None and sa[1].get('area', 0) > .03:
                al = sa[0]; ch_ = hero.height; cw_ = int(round(ch_ * w / h)); col = al.sum(0); cs = np.cumsum(col) / (col.sum() + 1e-6); x0_ = int(np.searchsorted(cs, .03)); x1_ = int(np.searchsorted(cs, .97)); cen_ = float((col * np.arange(len(col))).sum() / (col.sum() + 1e-6))
                ox = int(np.clip((x0_ + x1_) / 2 - cw_ / 2, 0, max(0, hero.width - cw_))) if (x1_ - x0_) <= cw_ * 1.05 else int(np.clip(cen_ - cw_ / 2, 0, max(0, hero.width - cw_)))      # subject fits the window: frame it whole; wider than the window: centre on its mass
                best = (0, ox)
                if best: return _ret(best[1], cw_)
        except Exception: pass
    if hero.width / hero.height > 1.5:                                                       # no faces, no clean subject mask: key art is composed around its centre, so lean on it hard (a texture at the far left beat the kneeling knight otherwise)
        g_ = cv2.GaussianBlur(cv2.cvtColor(np.asarray(hero.convert('RGB')), cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 2); sal_ = cv2.GaussianBlur(np.abs(cv2.Sobel(g_, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g_, cv2.CV_32F, 0, 1)), (0, 0), 9).sum(0); cw_ = int(round(hero.height * w / h))
        if cw_ < len(sal_):
            cs_ = np.concatenate([[0], np.cumsum(sal_)]); sc_ = (cs_[cw_:] - cs_[:-cw_]) * (1 - .7 * np.abs(np.linspace(-1, 1, len(cs_) - cw_)) ** 1.2); ox = int(np.argmax(sc_)); return _ret(ox, cw_)
    return np.asarray(crop.resize((w, h), Image.LANCZOS), np.float32) / 255

def hero_ok(A):
    """is the cropped key art strong enough to be a cover? (rejects flat / washed-out / near-empty crops; then the capsule with its baked title is used)"""
    g = cv2.cvtColor((np.clip(A, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32); gb = cv2.GaussianBlur(g, (0, 0), 1.5)
    ed = np.abs(cv2.Sobel(gb, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(gb, cv2.CV_32F, 0, 1)); en = float(ed.mean()); return g.std() / 255 >= .12 and en >= 10 and subject_edges(g) >= .09 and g.mean() / 255 <= .66 and not (float((g > 184).mean()) > .35 and float((A.max(2) - A.min(2)).mean()) < .28)     # washed-out / pale desaturated crops; + a hazy backdrop with no subject (Dave the Diver's empty reef: < 9 % of the pixels carry a real edge) is no cover either

def title_logo(title, fkey, max_w, max_h, col=(244, 238, 220)):
    """typeset title as an RGBA 'logo' (used when a game has no official logo file)"""
    ls, f = wrap2(title.upper(), fkey, max_w, 120, 26, 1); lh = int(f.size * 1.0); w_ = int(max(swidth(l, f, 1) for l in ls)) + 20
    im = Image.new('RGBA', (w_, lh * len(ls) + 20), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, l in enumerate(ls): spaced(d, (w_ / 2, 10 + lh * i + lh / 2), l, f, col + (255,), 1, 'm')
    return LG.fit(LG.load_logo(im, min_w=10) or im, max_w, max_h)

GRADES = ('natural', 'film', 'dusk', 'matte', 'vivid')
def grade_hero(A, mode, vig=.0):
    """tonal treatment of the key art so it reads as printed stock, not a screenshot. A float (h,w,3) 0..1.
    natural: untouched | film: gentle S-curve, teal shadows / warm highlights, highlight bloom | dusk: warm cast + deep vignette | matte: lifted blacks, softened colour (faded poster) | vivid: punchier"""
    A = A.copy(); h, w = A.shape[:2]; lm = A.mean(2, keepdims=True)
    if mode == 'film':
        A = np.clip((A - .5) * 1.10 + .5, 0, 1); sh = np.clip(1 - lm * 2.2, 0, 1); hi = np.clip(lm * 2 - 1, 0, 1)
        A = A + sh * np.array([-.012, .012, .03], np.float32) + hi * np.array([.03, .012, -.02], np.float32)
        bl = cv2.GaussianBlur(np.clip(A - .72, 0, 1), (0, 0), 14); A = A + bl * .55
    elif mode == 'dusk':
        A = A * np.array([1.04, .97, .90], np.float32); vig = max(vig, .35)
    elif mode == 'matte':
        g = lm; A = g + (A - g) * .86; A = .07 + .86 * A
    elif mode == 'vivid':
        g = lm; A = g + (A - g) * 1.14; A = np.clip((A - .5) * 1.06 + .5, 0, 1)
    if vig > 0:
        yy_, xx_ = np.mgrid[0:h, 0:w].astype(np.float32); r_ = np.hypot((xx_ - w / 2) / (w * .62), (yy_ - h * .48) / (h * .62)); A = A * (1 - vig * np.clip(r_, 0, 1) ** 2.4)[..., None]
    return np.clip(A, 0, 1)

def dominant_hue_colour(A):
    """the picture's most representative saturated colour (k-means over a thumbnail, weighted by saturation x sqrt(share)); returns rgb float 0..1"""
    t = cv2.resize(np.clip(A, 0, 1).astype(np.float32), (48, 72), interpolation=cv2.INTER_AREA).reshape(-1, 3); cv2.setRNGSeed(3)
    _, lab, cen = cv2.kmeans(t, 5, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1e-3), 3, cv2.KMEANS_PP_CENTERS); cnt = np.bincount(lab.ravel(), minlength=5) / len(t); best, bs = cen[0], -1
    for c, k in zip(cen, cnt):
        hsv = cv2.cvtColor(np.float32([[c]]), cv2.COLOR_RGB2HSV)[0, 0]; sc = k * (1 if (hsv[1] > .16 and .12 < hsv[2] < .97) else .25)            # the LARGEST coloured area names the spine (sky / ground), not a small saturated accent
        if sc > bs: bs, best = sc, c
    return best

def soft_spine_colour(A):
    """light, clean spine colour from the art's dominant hue (the pastel 'lavender Peak' look): returns an rgb 0..255 tuple"""
    c = dominant_hue_colour(A); h, s_, v_ = cv2.cvtColor(np.float32([[c]]), cv2.COLOR_RGB2HSV)[0, 0]
    rgb = cv2.cvtColor(np.float32([[[h, float(np.clip(s_ * .85, .3, .55)), float(np.clip(v_ * 1.1, .66, .82))]]]), cv2.COLOR_HSV2RGB)[0, 0]
    return tuple(int(x * 255) for x in rgb)

def subject_crop(img, size_frac=.36, avoid_top=.2, avoid_bot=.24, avoid=(), fg=None):
    """most salient square window of the (title-free) key art, away from the bands where logos print; returns RGB square"""
    im = img.convert('RGB'); sm = np.asarray(im.resize((160, max(1, round(160 * im.height / im.width)))), np.float32); h, w = sm.shape[:2]
    g = cv2.GaussianBlur(cv2.cvtColor(sm.astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 1.2)
    sal = np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1)) + 1.4 * np.abs(sm - sm.reshape(-1, 3).mean(0)).sum(2); sal = cv2.GaussianBlur(sal, (0, 0), 6)
    if fg is not None: f_ = cv2.resize(np.asarray(fg, np.float32), (w, h), interpolation=cv2.INTER_AREA); sal = sal * (.35 + .65 * np.clip(cv2.GaussianBlur(f_, (0, 0), 3), 0, 1))                # round 8 (owner: 'a character's face, avoiding the title'): the depth foreground (the subject) counts for more
    for bx_ in avoid:                                                                                                                   # baked title / logo boxes (picture px): a crop never takes lettering (the spine emblems showed 'JADE', 'ETERNAL', 'MAD')
        sx_, sy_ = w / im.width, h / im.height; sal[max(int(bx_[1] * sy_) - 4, 0):int(bx_[3] * sy_) + 5, max(int(bx_[0] * sx_) - 4, 0):int(bx_[2] * sx_) + 5] = -1e6
    sq0 = max(8, int(min(w, h) * size_frac * 1.9 if im.height > im.width else w * size_frac)); sq0 = min(sq0, w, h); ii = cv2.integral(sal); best, pos, sq = -1e18, (0, 0), sq0
    for sc_ in ((1., .8, .64, .5) if avoid else (1.,)):                                                                                    # with lettering to avoid: the window shrinks (and may start at the very top) until one clean of every title box exists
        sq_ = max(8, int(sq0 * sc_)); y_hi = max(0, min(h - sq_, int(h * (1 - avoid_bot)) - sq_)); y_lo = min(int(h * (avoid_top if sc_ == 1. else 0.)), y_hi); b_, p_ = -1e18, (0, 0)
        for y in range(y_lo, y_hi + 1, 3):
            for x in range(0, w - sq_ + 1, 3):
                v = ii[y + sq_, x + sq_] - ii[y, x + sq_] - ii[y + sq_, x] + ii[y, x]; c = 1 - .35 * abs((x + sq_ / 2) / w - .5)
                if v * c > b_: b_, p_ = v * c, (x, y)
        best, pos, sq = b_, p_, sq_
        if best > -1e5: break
    k = im.width / w; x, y = pos; return im.crop((int(x * k), int(y * k), int((x + sq) * k), int((y + sq) * k)))

def make_emblem(art, m, kind, size=66):
    """round spine emblem. kind: icon (the game's own icon) | subject (tight crop of the key art, never the logo) | monogram (initials). returns RGBA"""
    icon, hero = ASSETS.get('icon'), ASSETS.get('hero'); pic = hero if hero is not None else art                 # v3: the picture crop comes from the capsule when no hero was chosen
    if kind in ('auto', None):                                     # best available: the game's icon, unless it is flat (a plain disc / solid colour says nothing), then a crop of the picture
        flat_ = icon is not None and float(np.asarray(icon.convert('RGB').resize((64, 64)), np.float32).std(axis=(0, 1)).mean()) < 14
        if flat_: note('spine emblem', 'game icon', 'picture crop', 'the icon is a flat colour')
        kind = 'icon' if (icon is not None and not flat_) else 'subject'
    if kind == 'icon' and icon is None: kind = 'subject'; note('spine emblem', 'game icon', 'picture crop', 'no icon was supplied')
    LAYOUT['emblem_kind'] = kind
    S = size * 3; mk = Image.new('L', (S, S), 0); ImageDraw.Draw(mk).ellipse([0, 0, S - 1, S - 1], fill=255)
    if kind == 'icon':
        ic = icon.convert('RGBA').resize((S, S), Image.LANCZOS); al = np.asarray(ic)[..., 3]
        if al.min() < 200:                         # transparent icon: sit it on a plate whose tone contrasts with the glyph
            gl = float((np.asarray(ic.convert('L'), np.float32) * (al / 255.)).sum() / max((al / 255.).sum(), 1)) / 255.
            im = Image.new('RGB', (S, S), (24, 22, 24) if gl > .45 else (236, 230, 214)); im.paste(ic.convert('RGB'), (0, 0), ic.split()[3])
        else: im = ic.convert('RGB')
    elif kind == 'subject': im = subject_crop(pic, avoid=(FOCUS.get('title') or []) if pic is art else (), fg=FOCUS.get('fg') if pic is art else None).resize((S, S), Image.LANCZOS)
    else:
        a = np.asarray(art.convert('RGB').resize((32, 48)), np.float32).reshape(-1, 3).mean(0); bg = tuple(int(c * .55) for c in a); im = Image.new('RGB', (S, S), bg); d = ImageDraw.Draw(im)
        f, _ = fit_font('bebas', initials(m.title), S * .62, int(S * .55), 20); d.text((S / 2, S / 2 + S * .02), initials(m.title), font=f, fill=(244, 238, 220), anchor='mm')
    e = im.convert('RGBA'); e.putalpha(mk); return e.resize((size, size), Image.LANCZOS)

# ---------------------------------------------------------------- rental (TSR-style) + colour-spine families (types C and B of the 55-cover reference drop)
def front_art(art, hero, logo, m, st, n, seed, w, h, fbig):
    """key-art window of size (w,h): hero crop when strong enough, else saliency-cropped capsule. returns (float array, use_logo_overlay, logo_or_typeset)"""
    HA = hero_window(hero, w, h, seed) if hero is not None else None                    # (v3: a hero is only here when the user chose it)
    if hero is not None: LAYOUT['hero_used'] = True; return grade_hero(ink_treat(HA, n), random.Random(seed * 7 + 3).choice(['natural', 'film', 'film', 'dusk', 'matte', 'vivid']), .14), True, (logo if logo is not None else title_logo(m.title, fbig, w - 60, 190))
    ul_ = bool(logo is not None and title_free(art)); lg_ = logo if ul_ else None                    # v3: a capsule that shows no title of its own takes the real logo exactly like a hero does
    if logo is not None and not ul_: note('front logo', 'logo', 'the title in the picture', 'the capsule shows its own title and it could not be painted out cleanly')
    if is_wide(art): return wide_art(art, w, h, n, seed), ul_, lg_
    ah = w * art.height / art.width
    if .8 * h <= ah <= 1.3 * h: return fit_extend(art, w, h, n, seed, .3), ul_, lg_
    if .7 * h <= ah < .8 * h and title_clip_risk(art, w, h): return fit_extend(art, w, h, n, seed, .46), ul_, lg_
    return ink_treat(np.asarray(crop_window(art, 0, art.height, w / h).resize((w, h), Image.LANCZOS), np.float32) / 255, n), ul_, lg_

def overlay_logo(ink, A, x0, y0, lg, lmode, ACC, w, place, pad=44):
    """darken the art band and composite the (prepared) logo on the quietest of top / foot. mutates ink (A already pasted at x0,y0). returns the band used"""
    h = A.shape[0]; lgf = LG.fit(lg, w - 70, 210)
    gq = cv2.GaussianBlur(cv2.cvtColor((np.clip(A, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 1.5); en_ = np.abs(cv2.Sobel(gq, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(gq, cv2.CV_32F, 0, 1))
    if place is None:
        place = 'top' if float(en_[:260].mean()) * .85 < float(en_[-300:].mean()) else 'foot'
        pw = prot_win(w, h) if FOCUS_ON else []
        if pw:                                                                                          # a face under the logo beats a slightly busier band
            lw_, lh_ = lgf.width, lgf.height; ov = lambda r_: sum(w2 * _ov(r_, r) / max(_area(r_), 1.) for r, w2, _ in pw)
            ot, of_ = ov((w / 2 - lw_ / 2, pad, w / 2 + lw_ / 2, pad + lh_)), ov((w / 2 - lw_ / 2, h - pad - lh_, w / 2 + lw_ / 2, h - pad))
            if abs(ot - of_) > .1: place = 'top' if ot < of_ else 'foot'
    ab = int(lgf.height + 190)
    seg = A.copy(); seg = darken_rows(seg, 0, ab, .55, 1.) if place == 'top' else darken_rows(seg, h - ab - 40, h, 1., .45); paste_arr(ink, seg, x0, y0)
    cx, cy = x0 + w / 2, (y0 + pad + lgf.height / 2) if place == 'top' else (y0 + h - pad - lgf.height / 2)
    bgl = LG.bg_luminance(ink, (int(cx - lgf.width / 2), int(cy - lgf.height / 2), int(cx + lgf.width / 2), int(cy + lgf.height / 2))); l0 = lgf; lgf = LG.prepare(lgf, bgl, lmode, ACC)
    bad_ = 0.
    try:                                                                                                # a logo can pass on AVERAGE contrast and still vanish over part of the picture (Thronefall's navy logo, its tail on a navy rock): count the glyph pixels that sit on a near-equal tone
        gx0, gy0 = int(cx - lgf.width / 2), int(cy - lgf.height / 2); bg_ = cv2.GaussianBlur(np.asarray(ink.crop((gx0, gy0, gx0 + lgf.width, gy0 + lgf.height)).convert('L'), np.float32) / 255, (0, 0), 2.5); la_ = np.asarray(lgf.split()[3], np.float32) / 255; ll_ = np.asarray(lgf.convert('L'), np.float32) / 255; gp_ = la_ > .5
        if gp_.sum() > 60: rr_ = (np.maximum(bg_, ll_) + .05) / (np.minimum(bg_, ll_) + .05); bad_ = float((rr_[gp_] < 1.7).mean())
    except Exception: pass
    if lgf is l0 and (not LG.legible(l0, bgl) or bad_ > .16):
        pd_ = 40; pa_ = Image.new('L', (lgf.width + 2 * pd_, lgf.height + 2 * pd_), 0); pa_.paste(lgf.split()[3], (pd_, pd_))                      # padded, so the blur fades out instead of being cut at the logo's own bounding box (a visible plate)
        sh = Image.new('L', (W, H), 0); sh.paste(pa_.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(14)), (int(cx - lgf.width / 2) - pd_, int(cy - lgf.height / 2) - pd_))
        ink.paste(Image.new('RGB', (W, H), (8, 8, 10) if LG.logo_stats(l0)['lum'] >= bgl else (245, 240, 228)), (0, 0), sh.point(lambda v_: int(v_ * .5)))
    put_logo(ink, lgf, cx, cy, shadow=.6, blur=5, off=(2, 4)); LAYOUT['logo_band'] = place; reg('logo', (cx - lgf.width / 2, cy - lgf.height / 2, cx + lgf.width / 2, cy + lgf.height / 2)); return place

def paper_ground(n, base, vig=.16):
    a = np.array(base, np.float32)[None, None, :] * (.93 + .09 * n.lf(60, 5)[..., None] + .04 * n.hf(6, 2.5)[..., None] - .02)
    de = np.minimum.reduce([xx, W - 1 - xx, yy, H - 1 - yy]); a = a * (1 - vig * np.exp(-de / 40.)[..., None]); return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

def stripe_bands(bw, bh, kind, ncol, wid, th_deg, p0):
    """(band index, coverage 0..1) of ncol parallel colour bands, each `wid` px across, starting at offset p0 along the normal. kind: 'diag' runs up-right at th_deg, 'horiz' is horizontal"""
    yy_, xx_ = np.mgrid[0:bh, 0:bw].astype(np.float32); th = np.deg2rad(th_deg if kind == 'diag' else 0.)
    P = xx_ * np.sin(th) + yy_ * np.cos(th) - p0; idx = np.floor(P / wid); cov = np.clip(P + .8, 0, 1) * np.clip(ncol * wid - P + .8, 0, 1); return np.clip(idx, 0, ncol - 1).astype(np.int32), cov

def stripe_layer(bw, bh, kind, cols, wid, th_deg, p0):
    """premultiplied colour (bh,bw,3) and coverage (bh,bw) of the stripe set, drawn at 2x and averaged down so the diagonal edges are smooth"""
    idx, cov = stripe_bands(bw * 2, bh * 2, kind, len(cols), wid * 2, th_deg, p0 * 2); C = np.asarray(cols, np.float32)[idx] / 255 * cov[..., None]
    return cv2.resize(C, (bw, bh), interpolation=cv2.INTER_AREA), cv2.resize(cov, (bw, bh), interpolation=cv2.INTER_AREA)

VHS_COMBOS = ((.30, (('vhs_box', 58),)), (.14, (('fmt_vhsc', 64),)), (.12, (('hifi_vhs_stereo', 48),)), (.14, (('dolby_box', 60), ('vhs_box', 58))), (.10, (('hifi_stack_vhs', 54),)), (.08, (('fmt_hi8', 60),)), (.06, (('dolby_dd', 34), ('vhs_box', 56))), (.06, (('hifi_block', 44), ('vhs_box', 56))))      # (weight, [(glyph, width px), ...] stacked bottom-up) - the format marks the owner asked to see varied

def vhs_stack(seed, col, scale=1.):
    """the spine's format mark: a seeded combination from VHS_COMBOS (boxed VHS, VHS-C, Hi-Fi, Dolby over VHS ...) as a list of tinted RGBA glyphs, top to bottom; shared by the families that carry one"""
    out = []
    for nm_, wg_ in random.Random(seed * 41 + 3).choices(VHS_COMBOS, [c[0] for c in VHS_COMBOS])[0][1]:
        g_ = glyph_mark(nm_, col, w=int(wg_ * scale))
        if g_ is not None: out.append(g_)
    return out or [vhs_box(col)]

def stamp_stack(ink, marks, cx, y_bottom, gap=12):
    """stamp `marks` (top to bottom) centred on cx with the last one's bottom edge at y_bottom; returns the top y of the stack"""
    y = y_bottom
    for g_ in reversed(marks): y -= g_.height; stamp(ink, g_.convert('RGB'), (int(cx - g_.width / 2), y), 'spine glyph', g_.split()[3], panel='spine'); y -= gap
    return y + gap

def _text_mask(text, fkey, w, h, size_hi, size_lo, rot=0, sp=1, anchor='mm'):
    f, _ = fit_font(fkey, text, w, size_hi, size_lo, sp); im = Image.new('L', (int(w + 30), int(f.size * 1.5)), 0); dd = ImageDraw.Draw(im); spaced(dd, (im.width / 2, im.height / 2), text, f, 255, sp, 'm')
    return im.rotate(rot, expand=True) if rot else im

EXPOSED_TEX = True      # exposed paper everywhere gets the felted fibre texture + dirt tone + leftover-ink streaks of `edgewear` (False = the old flat paper colour; A/B)

VHS_SWAP = (('vhs_box', .30), ('fmt_vhsc', .20), ('fmt_hi8', .12), ('hifi_vhs_stereo', .16), ('stack', .22))      # what replaces a family's hand-drawn boxed VHS mark (owner 2026-11-05: every family pools from the glyph variables)

def ground_fill(ink, x0, y0, x1, y1, skip=(), feather=3):
    """round 12 (owner: 'there is ALWAYS a square around the VHS glyph'): an old boxed mark is painted out with the GROUND ITSELF, not a flat rectangle of one colour. The fill is the spine's own ground colour read from the strips ABOVE and BELOW the box (median, so a stripe or the emblem beside it cannot bias it) and blended down the box, plus ONLY the fine texture (grain / wear) of a quiet patch of the same spine; its edge is feathered and it never covers another registered print (the emblem just above the box). In place."""
    a = np.asarray(ink, np.float32).copy(); ih, iw = a.shape[:2]; x0, y0, x1, y1 = max(int(x0) - 2, 0), max(int(y0) - 2, 0), min(int(x1) + 2, iw), min(int(y1) + 2, ih); rw, rh = x1 - x0, y1 - y0
    if rw < 4 or rh < 4: return
    oth = np.zeros((ih, iw), np.uint8); blk_ = [tuple(b_) for b_ in LAYOUT.get('emb', ())]
    boxes_ = [tuple(it_.box) for it_ in PRINT.items if it_.panel == 'spine' and it_ not in skip and it_.kind != 'cutout'] + blk_
    for bx_ in boxes_: oth[max(int(bx_[1]) - 3, 0):max(int(bx_[3]) + 4, 0), max(int(bx_[0]) - 3, 0):max(int(bx_[2]) + 4, 0)] = 1
    def strip(ya, yb, xa, xb):
        ya, yb, xa, xb = max(ya, 0), min(yb, ih), max(xa, 0), min(xb, iw)
        if yb <= ya or xb <= xa: return None
        px = a[ya:yb, xa:xb][oth[ya:yb, xa:xb] == 0]
        return np.median(px, 0) if len(px) >= 24 else None
    top, bot = strip(y0 - 9, y0 - 2, x0, x1), strip(y1 + 2, y1 + 9, x0, x1); lef, rig = strip(y0, y1, x0 - 9, x0 - 2), strip(y0, y1, x1 + 2, x1 + 9)
    ys_ = np.linspace(0, 1, rh, dtype=np.float32)[:, None, None]
    if top is not None and bot is not None: smooth = (top * (1 - ys_) + bot * ys_) * np.ones((1, rw, 1), np.float32)
    elif top is not None or bot is not None: smooth = np.ones((rh, rw, 1), np.float32) * (top if top is not None else bot)
    elif lef is not None and rig is not None: smooth = np.ones((rh, 1, 1), np.float32) * (lef * (1 - np.linspace(0, 1, rw, dtype=np.float32)[None, :, None]) + rig * np.linspace(0, 1, rw, dtype=np.float32)[None, :, None])
    else:
        mk = np.zeros((ih, iw), np.uint8); mk[y0:y1, x0:x1] = 255; smooth = cv2.GaussianBlur(cv2.inpaint(np.clip(a, 0, 255).astype(np.uint8), mk, 6, cv2.INPAINT_TELEA).astype(np.float32), (0, 0), 6)[y0:y1, x0:x1]
    smooth = np.broadcast_to(smooth, (rh, rw, 3)).astype(np.float32); hf = None
    for dy in (-(rh + 14), rh + 14, -(rh + 50), rh + 50, -(rh + 96), rh + 96, -(rh + 150), rh + 150):
        sy = y0 + dy
        if sy < 6 or sy + rh > ih - 6 or oth[max(sy - 4, 0):sy + rh + 4, max(x0 - 4, 0):x1 + 4].any(): continue
        src = a[sy:sy + rh, x0:x1]
        if float(src.std((0, 1)).mean()) > 22: continue
        hf = src - cv2.GaussianBlur(src, (0, 0), 4); break
    if hf is None: hf = (np.random.default_rng(7).normal(0, 4.5, smooth.shape)).astype(np.float32)
    m = np.zeros((rh + 2 * feather * 3, rw + 2 * feather * 3), np.float32); m[feather * 3:-feather * 3, feather * 3:-feather * 3] = 1.; m = cv2.GaussianBlur(m, (0, 0), feather)[feather * 3:-feather * 3, feather * 3:-feather * 3]
    m = (m * (1 - cv2.GaussianBlur(oth[y0:y1, x0:x1].astype(np.float32), (0, 0), 1.5)))[..., None]; a[y0:y1, x0:x1] = (smooth + hf) * m + a[y0:y1, x0:x1] * (1 - m)
    ink.paste(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)))

def vhs_pass(ink, seed):
    """roadmap V2: the older families draw their own boxed 'VHS' mark and register its rect in LAYOUT['vhs_rect']; ~70 % of covers swap it for a pooled mark - the plain / VHS-C / Hi8 / Hi-Fi stereo glyph or a Dolby-over-VHS stack - drawn in the box's own place (the old box is painted out with its own background first)"""
    rc = LAYOUT.get('vhs_rect'); r_ = random.Random(seed * 43 + 11)
    if not rc or r_.random() >= .7: return
    x0, y0, x1, y1 = (int(round(v)) for v in rc); a = np.asarray(ink); ih, iw = a.shape[:2]
    if x0 < 6 or y0 < 8 or x1 > iw - 6 or y1 > ih - 8: return
    inner = a[y0 + 5, x0 + 5].astype(np.float32); ring = np.median(np.concatenate([a[y0 - 6, x0:x1], a[min(y1 + 6, ih - 1), x0:x1]]).astype(np.float32), 0)
    filled = float(np.abs(inner - ring).max()) > 40; pad = 3; bg = tuple(int(v) for v in ring); L_ = float(np.asarray(bg, np.float32) @ np.array([.299, .587, .114], np.float32)) / 255                  # round 12: a filled plate is painted out too (the new mark sits on the spine's own ground, never on a square)
    col = (246, 240, 224) if L_ < .52 else (24, 20, 20); rw, rh = x1 - x0, y1 - y0; cx = (x0 + x1) / 2
    kind = r_.choices([k for k, _ in VHS_SWAP], [w_ for _, w_ in VHS_SWAP])[0]
    if kind == 'hifi_vhs_stereo' and rh < 44: kind = 'fmt_vhsc'
    marks = []
    if kind == 'stack':
        g1 = glyph_mark('dolby_box', col, w=rw - 14); g2 = glyph_mark('vhs_box', col, w=int((rw - 14) * .8))
        marks = [g for g in (g1, g2) if g is not None]
    else:
        wg = {'vhs_box': min(rw - 8, 66), 'fmt_vhsc': min(rw - 4, 72), 'fmt_hi8': min(rw - 24, 56), 'hifi_vhs_stereo': min(int(.838 * (rh + 6)), 52)}[kind]; g = glyph_mark(kind, col, w=max(wg, 24)); marks = [g] if g is not None else []
    own_ = [it_ for it_ in PRINT.items if it_.panel == 'spine' and it_.kind == 'text' and _ov(it_.box, (x0 - 3, y0 - 3, x1 + 3, y1 + 3)) >= .8 * max((it_.box[2] - it_.box[0]) * (it_.box[3] - it_.box[1]), 1)]       # the old mark's own registered text (a plain 'VHS' line, its HI-FI caption): painted out below, so it must not block its replacement
    def place(mk):
        tt = sum(g.height for g in mk) + 10 * (len(mk) - 1)
        if y0 > 380 and tt > rh: yt = y1 - tt
        elif tt > rh: yt = y0
        else: yt = y0 + (rh - tt) // 2
        bx = (cx - max(g.width for g in mk) / 2 - 3, yt - 3, cx + max(g.width for g in mk) / 2 + 3, yt + tt + 3)
        ok = 4 <= yt and yt + tt <= ih - 4 and not any(_ov((bx[0], bx[1] - 8, bx[2], bx[3]), (e_[0] - 8, e_[1] - 8, e_[2] + 8, e_[3] + 8)) > 0 for e_ in LAYOUT.get('emb', ())) and not any(it_.panel == 'spine' and it_.kind != 'cutout' and it_ not in own_ and _ov((bx[0] + 2, bx[1] + 2, bx[2] - 2, bx[3] - 2), it_.box) > 0 for it_ in PRINT.items)       # never into the spine title / another print
        return ok, yt, tt
    ok, ytop, tot = place(marks) if marks else (False, 0, 0)
    if not ok:                                                                                                   # too tall for the room: the single boxed mark, else keep the hand-drawn one
        g = glyph_mark('vhs_box', col, w=min(rw - 8, 66)); marks = [g] if g is not None else []
        ok, ytop, tot = place(marks) if marks else (False, 0, 0)
    if not ok: return
    for it_ in own_: PRINT.items.remove(it_)
    ground_fill(ink, x0 - pad, y0 - pad, x1 + pad, y1 + pad, skip=own_)
    if tot > rh: ground_fill(ink, x0 - pad, min(ytop - 3, y0 - pad), x1 + pad, max(y1 + pad, ytop + tot + 3), skip=own_)        # a taller mark grows the ground downward too (top-aligned: it used to hang out of the box and vanish on the paper)
    y = ytop
    for g in marks: stamp(ink, g.convert('RGB'), (int(cx - g.width / 2), y), 'spine glyph', g.split()[3], panel='spine'); y += g.height + 10
