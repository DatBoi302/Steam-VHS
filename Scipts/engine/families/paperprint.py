"""Family "paperprint": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import zlib
import numpy as np, cv2
from PIL import Image, ImageFilter
import logo_engine as LG
import constraints as CN
from engine.state import ASSETS, LAYOUT
from engine.base import ImageDraw, W, H
from engine.draw import font, lum, spaced, hsv_to_rgb
from engine.focus import PRINT, stamp
from engine.parts import put_logo, catno, barcode, ss_layer, put, paste_arr, vspine_text, MOOD_FONTS, mood_of, studio_mark, make_emblem, front_art, paper_ground

# ---------------------------------------------------------------- paperprint (Metal Gear / Prototype references): art printed straight onto bright paper, bold colour spine with a giant outlined logo
def edge_feather(h, w, px, sides=('l', 't', 'b', 'r')):
    m = np.ones((h, w), np.float32); yy_, xx_ = np.mgrid[0:h, 0:w].astype(np.float32)
    for sd in sides:
        d_ = {'l': xx_, 'r': w - 1 - xx_, 't': yy_, 'b': h - 1 - yy_}[sd]; t = np.clip(d_ / px, 0, 1); m = np.minimum(m, t * t * (3 - 2 * t))
    return m

def outlined(logo, col, outline_col, px=3, keep=False, bg=None):
    """RGBA logo recoloured to `col` with a hard `outline_col` outline px wide (reads on any colour)"""
    if not keep and LG.logo_stats(logo)['tone_sd'] > .2: logo = LG.plates(logo)                    # a flat one-ink print of a logo with a dark plate behind its lettering (Doom's ETERNAL banner) was a solid blob: only the lettering is kept
    a = logo.split()[3]; aa_ = np.asarray(a, np.uint8); dt_ = cv2.distanceTransform((aa_ > 128).astype(np.uint8), cv2.DIST_L2, 3); core_ = dt_[dt_ > 1.]
    stroke_ = 2. * float(np.percentile(core_, 75)) if core_.size else 8.; px = int(max(1, min(px, round(stroke_ / 2.6))))
    if bg is not None and stroke_ < 9. and not keep:                                                                                          # thin lettering: no keyline at all - it prints in whichever of the two inks contrasts more with the ground
        lb_ = lum(tuple(bg)); col = outline_col if abs(lum(outline_col) - lb_) > abs(lum(col) - lb_) else col; px = 0                       # a hair-thin wordmark (Hades' serifs) drowned in a 3 px keyline and printed as a dark smudge: the keyline never exceeds ~40 % of the stroke
    pad = px + 2; big = Image.new('L', (logo.width + pad * 2, logo.height + pad * 2), 0); big.paste(a, (pad, pad)); ol = big.filter(ImageFilter.MaxFilter(px * 2 + 1)) if px > 0 else big
    out = Image.new('RGBA', big.size, outline_col + (0,)); out.putalpha(ol)
    if keep: fg = Image.new('RGBA', big.size, (0, 0, 0, 0)); fg.paste(logo, (pad, pad)); out.alpha_composite(fg); return out                  # the logo keeps its own colours (coloured / multi-colour wordmarks)
    fg = Image.new('RGBA', big.size, col + (0,)); fg.putalpha(big); out.alpha_composite(fg); return out

def build_paperprint(art, m, st, pal, plan, n, seed):
    import random
    r = random.Random(seed * 89 + 31); logo = ASSETS.get('logo'); hero = ASSETS.get('hero'); fsub, fbig = MOOD_FONTS[mood_of(m)]; FX0 = CN.GEO.face_x0; FW = W - FX0
    paper = r.choice([(246, 243, 236), (244, 240, 228), (250, 248, 244)]); acc = st.accent or (pal['raw_accent'] if lum(pal['raw_accent']) > .05 else (200, 40, 36))
    h_, s_, v_ = cv2.cvtColor(np.uint8([[acc]]), cv2.COLOR_RGB2HSV)[0, 0] / np.array([1., 255., 255.]); acc = hsv_to_rgb(float(h_) * 2, float(np.clip(s_ * 1.1, .6, .92)), float(np.clip(v_, .62, .88))); AINK = (250, 246, 238) if lum(acc) < .3 else (20, 18, 18)
    ink = paper_ground(n, paper, .08)
    A, use_lg, lg = front_art(art, hero, logo, m, st, n, seed, FW, H, fbig); A = np.asarray(A, np.float32)
    msk = edge_feather(H, FW, r.choice([12, 20, 30]), ('l', 't', 'b') if r.random() < .5 else ('l', 't', 'b', 'r')); P = np.asarray(ink, np.float32)[:, FX0:] / 255      # LT65 (owner: tone the fade down a bit): the feather was 18 / 30 / 46 px
    mix = P * (1 - msk[..., None]) + A * msk[..., None]                                                    # art over paper, feathered into it
    paste_arr(ink, np.clip(mix, 0, 1), FX0, 0)
    if lg is None and logo is not None: lg = logo
    if use_lg is False and logo is not None and hero is None: lg = None            # capsule art already carries its title
    d = ImageDraw.Draw(ink)
    if lg is not None:
        lgf = LG.fit(lg, FW - 60, 150 if lg.width / lg.height > 2.2 else 200); mono_ = LG.logo_stats(lgf)['tone_sd'] < .3 and not LG.mixed(lgf); lp = outlined(lgf, (250, 248, 244), (16, 14, 14), 4, keep=LG.logo_stats(lgf)['sat'] > .33) if mono_ else lgf
        cx_ = FX0 + FW / 2; cy_ = H - 70 - lgf.height / 2
        put_logo(ink, lp, cx_, cy_, shadow=.35, blur=3, off=(1, 3))
    # ---- spine: bold colour, giant outlined logo, emblem, disc / VHS boxes, barcode
    d = ImageDraw.Draw(ink); d.rectangle([0, 0, 119, H], fill=acc); d.rectangle([119, 0, 122, H], fill=tuple(int(c * .6) for c in acc))
    noise = (n.hf(98, .8)[:, :119, None] - .5) * 16; sp = np.asarray(ink, np.float32); sp[:, :119] += noise; ink = Image.fromarray(np.clip(sp, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(ink)
    em = make_emblem(art, m, st.emblem_src or 'auto', 56); ink.paste(em.convert('RGB'), (31, 16), em.split()[3]); LAYOUT.setdefault('emb', []).append(((31, 16)[0], (31, 16)[1], (31, 16)[0] + em.width, (31, 16)[1] + em.height)); put(ink, ss_layer(lambda dd, k: dd.ellipse([29 * k, 14 * k, 89 * k, 74 * k], outline=AINK + (255,), width=int(2.4 * k)))); d = ImageDraw.Draw(ink)
    top_y, bot_y = 92, 700
    if logo is not None:
        sl, rot = LG.fit_spine(LG.crisp(logo), bot_y - top_y, min(104, CN.GEO.spine_label_w))
        if LG.logo_stats(sl)['sat'] > .5 and LG.near_ground(sl, acc): sl = LG.plated(sl, lum(acc)); LAYOUT['spine_logo_slab'] = LG.has_slab(sl) or (.08 if lum(acc) >= .5 else .92); LAYOUT['spine_logo_plate'] = True                     # round 12 (Cyberpunk): a yellow logo on a yellow spine keeps its colours on a plate (the plate is its own tile for spine_logo_fix)
        else: sl = outlined(sl, AINK, (16, 14, 14) if lum(acc) < .3 else (250, 246, 238), 3, keep=LG.mixed(sl) or LG.logo_stats(sl)['sat'] > .33, bg=acc)
        stamp(ink, sl.convert('RGB'), (int(60 - sl.width / 2), int((top_y + bot_y) / 2 - sl.height / 2)), 'spine logo', sl.split()[3], panel='spine')
    else: vspine_text(ink, m.title, fbig, 90, 28, AINK, 60, (top_y + bot_y) / 2, bot_y - top_y - 10)
    d = ImageDraw.Draw(ink)
    if PRINT.once('studio'): sm_ = studio_mark(m, AINK, 96, 34, lum(acc)); stamp(ink, sm_.convert('RGB'), (int(60 - sm_.width / 2), 708), 'studio mark', sm_.split()[3], panel='spine')
    LAYOUT['vhs_rect'] = (20, 748, 100, 790); put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([20 * k, 748 * k, 100 * k, 790 * k], 4 * k, outline=AINK + (255,), width=int(2.4 * k)))); d = ImageDraw.Draw(ink); d.text((60, 769), 'VHS', font=font('bebas', 30), fill=AINK, anchor='mm')
    barcode(d, 24, 810, 72, 40, AINK, zlib.crc32(m.title.encode())); spaced(d, (60, 868), 'COMPACT DISC' if r.random() < .5 else catno(m), font('med', 10), AINK, 1, 'm')
    LAYOUT['box'] = (FX0 + 16, 16, W - 16, (H - 240) if lg is not None else (H - 60)); return ink
