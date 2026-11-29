"""Family "sleeve": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import numpy as np, cv2
from PIL import Image
import logo_engine as LG
import constraints as CN
from engine.state import ASSETS, LAYOUT
from engine.base import ImageDraw, W, H
from engine.draw import font, lum, spaced, swidth, fit_font
from engine.focus import _po, reg
from engine.parts import match_stripes, credit, ss_layer, put, paste_arr, GROUNDS, stripe_set, ell, vspine_text, window_art, rec_mins, MOOD_FONTS, mood_of

def stripes_text(ink, text, key, size, cx, cy, cols, ground, sp=-2, top_col=None):
    """big numeral filled with horizontal stripes (Recoton-style): the upper quarter stays solid, the rest is cut into the stripe colours"""
    f2 = font(key, size * 2); w_ = int(swidth(text, f2, sp * 2)) + 80; h_ = int(size * 2.6); m_ = Image.new('L', (w_, h_), 0); spaced(ImageDraw.Draw(m_), (w_ / 2, h_ / 2), text, f2, 255, sp * 2, 'm')
    bb = m_.getbbox()
    if not bb: return 0, 0
    m_ = m_.crop(bb); m_ = m_.resize((m_.width // 2, m_.height // 2), Image.LANCZOS); fill = Image.new('RGB', m_.size, top_col or ground); fd = ImageDraw.Draw(fill); hh = m_.height; K = len(cols); top = int(hh * .26)
    for i, c in enumerate(cols): fd.rectangle([0, top + int((hh - top) * i / K), m_.width, top + int((hh - top) * (i + 1) / K)], fill=c)
    ink.paste(fill, (int(cx - m_.width / 2), int(cy - m_.height / 2)), m_); return m_.width, m_.height

def ink_on(ink, box, dark, light):
    """whichever of two inks reads better over the picture region `box` of `ink` (mean luminance of what is already printed there)"""
    a = np.asarray(ink.crop(tuple(int(v_) for v_ in box)).convert('L'), np.float32) / 255.
    return light if a.size and float(a.mean()) < .5 else dark

def build_sleeve(art, m, st, pal, plan, n, seed):
    """real-tape-sleeve language (Recoton numerals, JVC fans, Hitachi rings) wrapped round the game: motif zone up top, title band, rounded picture window, credits; spine = ground + stripe stack"""
    import random
    r = random.Random(seed * 71 + 37); logo = ASSETS.get('logo'); hero = ASSETS.get('hero'); fsub, fbig = MOOD_FONTS[mood_of(m)]
    motif = _po(st.motif, r.choice(['numeral', 'fan', 'ring'])); gname = _po(st.ground, r.choice(['cream', 'black', 'paper', 'cream']), GROUNDS); G = dict(GROUNDS[gname]); G['ink'] = tuple(int(c * (.80 if lum(G['bg']) > .3 else .95) + b * (.20 if lum(G['bg']) > .3 else .05)) for c, b in zip(G['ink'], G['bg'])); LAYOUT['ground'] = G['bg']        # soft ink: the type sits in the paper instead of cutting it
    cols = stripe_set(match_stripes(_po(st.stripes, r.choice(['rainbow', 'rainbow', 'muted', 'art', 'sunset', 'cool'])), st, pal), pal); K = len(cols); FX0 = CN.GEO.face_x0; FW = W - FX0; mins = rec_mins(m)
    ink = Image.new('RGB', (W, H), G['bg']); rr = r.choice([20, 34, 46])
    tn_ = np.linspace(-1, 1, H, dtype=np.float32)[:, None, None] * (3. if gname == 'black' else -5.); ink = Image.fromarray(np.clip(np.asarray(ink, np.float32) + (n.hf(97, 1.0)[..., None] - .5) * (10 if gname == 'black' else 6) + tn_, 0, 255).astype(np.uint8))
    cx0, cy0, mw, mh = FX0 + 20, 22, FW - 40, 430
    if motif == 'numeral':
        d = ImageDraw.Draw(ink); spaced(d, (cx0, 38), 'VIDEO CASSETTE', font('mont9', 16), G['ink'], 3)
        num = str(mins if mins >= 100 else 120); sz = 118 if len(num) <= 3 else 100
        stripes_text(ink, num, 'mont9', sz, W - 30 - .31 * sz * len(num), 84, cols, G['bg'], top_col=G['ink']); d = ImageDraw.Draw(ink)
        spaced(d, (cx0, 67), 'ULTRA COLOR', font('mont7', 15), G['ink'], 3); spaced(d, (cx0, 88), 'HIGH GRADE TAPE', font('mont7', 15), G['ink'], 3)
        d.rectangle([cx0, 105, cx0 + 118, 129], outline=G['soft'], width=2); spaced(d, (cx0 + 59, 117), 'HQ RATED', font('mont7', 13), G['soft'], 2, 'm')
    elif motif == 'fan':
        def fan(dd, k):
            ox, oy = FX0 - 40, 152; sw_ = 34
            for i, c in enumerate(cols):
                a0 = np.radians(8 + i * 8.5); a1 = np.radians(8 + (i + 1) * 8.5); L = 900
                dd.polygon([(ox * k, oy * k), ((ox + L * np.cos(a0)) * k, (oy - L * np.sin(a0)) * k), ((ox + L * np.cos(a1)) * k, (oy - L * np.sin(a1)) * k)], fill=c + (255,))
        lay = ss_layer(fan); mk = Image.new('L', (W, H), 0); ImageDraw.Draw(mk).rectangle([FX0, 0, W, 152], fill=255); ink.paste(lay.convert('RGB'), (0, 0), Image.fromarray(np.minimum(np.asarray(lay.split()[3]), np.asarray(mk))))
        d = ImageDraw.Draw(ink); d.rectangle([FX0, 0, W, 6], fill=G['ink']); f1 = font('mont9', 58); hq_ = ink_on(ink, (W - 130, 24, W - 20, 120), G['ink'], G['bg']); spaced(d, (W - 24 - swidth('HQ', f1, 2), 56), 'HQ', f1, hq_, 2); spaced(d, (W - 24 - swidth(f'{mins} MIN', font('mont7', 18), 3), 100), f'{mins} MIN', font('mont7', 18), hq_, 3)
    else:
        d = ImageDraw.Draw(ink); R_ = 60; cx_, cy_ = FX0 + FW / 2, 82 + max(0, K - 5) * 4                                   # a tall stripe set needs the ring lower so the free part under the stripes still holds 'VHS'
        def ring(dd, k):
            dd.ellipse([(cx_ - R_) * k, (cy_ - R_) * k, (cx_ + R_) * k, (cy_ + R_) * k], fill=G['bg'] + (255,), outline=G['ink'] + (255,), width=int(5 * k))
        put(ink, ss_layer(ring)); disc = Image.new('L', (W * 3, H * 3), 0); ImageDraw.Draw(disc).ellipse([(cx_ - R_ + 14) * 3, (cy_ - R_ + 14) * 3, (cx_ + R_ - 14) * 3, (cy_ + R_ - 14) * 3], fill=255); disc = disc.resize((W, H), Image.LANCZOS)
        bands = Image.new('RGB', (W, H), G['bg']); bd = ImageDraw.Draw(bands)
        for i, c in enumerate(cols): bd.rectangle([0, 18 + i * 12, W, 18 + (i + 1) * 12 - 1], fill=c)                    # round 12 (owner): the stripes in the ring are the SPINE's stripes carried across (same rows, same height), seen through the round window
        ink.paste(bands, (0, 0), disc); d = ImageDraw.Draw(ink); fy0_, fy1_ = max(18 + K * 12, cy_ - R_ + 14) + 4, cy_ + R_ - 14 - 3; vs_ = int(min(22, (fy1_ - fy0_) * .9)); vy_ = (fy0_ + fy1_) / 2          # 'VHS' sits in the free part of the ring, under the stripes (it used to straddle the top stripe and lose its top)
        if vs_ >= 12: spaced(d, (cx_, vy_), 'VHS', font('mont9', vs_), G['ink'], 3, 'm')
        else: spaced(d, (cx_, cy_ + R_ * .5), 'VHS', font('mont9', 14), ink_on(ink, (cx_ - 40, cy_ + R_ * .5 - 14, cx_ + 40, cy_ + R_ * .5 + 14), G['ink'], G['bg']), 2, 'm')
        spaced(d, (cx_, cy_ + R_ + 16), '', font('mont7', 1), G['ink'], 0, 'm'); spaced(d, (cx0, 82), 'HIGH QUALITY', font('mont7', 12), G['ink'], 2); spaced(d, (W - 22 - swidth('VIDEO CASSETTE', font('mont7', 12), 2), 82), 'VIDEO CASSETTE', font('mont7', 12), G['ink'], 2)          # round 7: 14 px / 3 px tracking ran under the ring (the V was hidden)
    # ---- title band
    ty0 = 154 if motif == 'numeral' else 160; lgf = None; reg('text', (FX0 + 10, 14, W - 10, 236)); LAYOUT['win'] = (FX0 + 14, 240, W - 14, 806)                               # round 6 overhaul (PROTOTYPE): the motif zone is a 150 px header and the picture is the hero (window 316 -> 562 px tall); v2 had a 430 px motif over a letterbox window
    if logo is not None: lgf = LG.spine_ready(LG.fit_head(logo, FW - 56, 64), lum(G['bg']), G['ink'])
    if lgf is not None: ink.paste(lgf.convert('RGB'), (int(FX0 + FW / 2 - lgf.width / 2), int(ty0 + 32 - lgf.height / 2)), lgf.split()[3])
    else:
        tt_ = m.title.upper(); spaced(ImageDraw.Draw(ink), (FX0 + FW / 2, ty0 + 32), tt_, fit_font('mont9', tt_, FW - 36, 58, 20, 1)[0], G['ink'], 1, 'm')
    # ---- rounded picture window
    sy0 = 820 if K <= 5 else 800; wx, wy, ww, wh = FX0 + 18, 244, FW - 36, sy0 - 18 - 244; A = window_art(art, ww, wh, n, seed)
    mk = Image.new('L', (ww * 3, wh * 3), 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, ww * 3 - 1, wh * 3 - 1], rr * 3, fill=255); mk = mk.resize((ww, wh), Image.LANCZOS)
    shd_ = np.zeros((H, W), np.float32); shd_[wy + 8:wy + 8 + wh, wx + 3:wx + 3 + ww] = np.asarray(mk, np.float32) / 255; shd_ = cv2.GaussianBlur(shd_, (0, 0), 8); ink = Image.fromarray(np.clip(np.asarray(ink, np.float32) * (1 - .30 * shd_[..., None]), 0, 255).astype(np.uint8))
    paste_arr(ink, A, wx, wy, mk)
    put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([(wx - 3) * k, (wy - 3) * k, (wx + ww + 3) * k, (wy + wh + 3) * k], (rr + 3) * k, outline=G['soft'] + (255,), width=int(2. * k)))); d = ImageDraw.Draw(ink)
    ct, fc = credit(m, FW - 40, 12, 9, 2); spaced(d, (FX0 + FW / 2, ty0 + 72), ell(ct, fc, FW - 40, 2), fc, G['soft'], 2, 'm')
    # ---- spine
    d.rectangle([0, 0, 116, H], fill=G['bg']); d.rectangle([116, 0, 119, H], fill=G['soft']); d.line([120, 0, 120, H], fill=G['ink'], width=1)
    for i, c in enumerate(cols): d.rectangle([0, 18 + i * 12, 111, 18 + (i + 1) * 12 - 1], fill=c)
    for i, c in enumerate(cols): d.rectangle([0, 820 + i * 10, 111, 820 + i * 10 + 6], fill=c) if K <= 5 else d.rectangle([0, 800 + i * 8, 111, 800 + i * 8 + 4], fill=c)
    for i, c in enumerate(cols): d.rectangle([117, 820 + i * 10, W, 820 + i * 10 + 6], fill=c) if K <= 5 else d.rectangle([117, 800 + i * 8, W, 800 + i * 8 + 4], fill=c)
    y_top = 24 + K * 12 + 14; vspine_text(ink, m.title.upper(), 'mont9', 68, 22, G['ink'], 58, (y_top + 790) / 2, 790 - y_top - 20)
    LAYOUT['box'] = (wx + 8, wy + 8, wx + ww - 8, wy + wh - 8); return ink
