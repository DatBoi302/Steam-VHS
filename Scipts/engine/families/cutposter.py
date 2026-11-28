"""Family "cutposter": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import random
import numpy as np, cv2
from PIL import Image
import logo_engine as LG
import constraints as CN
from engine.state import ASSETS, FOCUS, LAYOUT
from engine.base import ImageDraw, W, H, BLACK
from engine.draw import fit_font, hsv_to_rgb
from engine.focus import reg
from engine.art_look import ink_treat
from engine.parts import put_logo, spine_classic, paste_arr, vhs_code, MOOD_FONTS, mood_of, title_logo, stripe_layer
from engine.subject import _logo_card, _loose_subject, _subject_redraw, _subject_art, _subject_gate

def build_cutposter(art, m, st, pal, plan, n, seed):
    """the character CUT OUT of the picture and worked into a graphic VHS cover: paper (or bold, subject-coloured) ground, a giant tape code and a stripe set in the subject's own hues behind, the subject big in front (bleeding off the bottom), a soft shadow / offset plate,
    the title (real logo, else the baked title's own pixels) in front at the top. Needs a depth map (assets.depth: the cut-out); without one it falls back to the `layered` family."""
    fgA = _subject_gate(art)                                                                            # is the main blob a CHARACTER (compact, whole, not a ground strip / a fragment; spans most of the picture's height: legs only is a fragment)? one gate for cutposter / atari / noirpanel
    if fgA is None:                                                                                     # v3: no clean character. A family the user picked is still printed (looser cut-out, else a die-cut window of the picture); an auto draw is drawn again
        if not (st.pin or st.allowed) or _logo_card(art): return _subject_redraw(art, m, st, pal, plan, n, seed)
        fgA = _loose_subject(art, 'cutposter')
    r = random.Random(seed * 73 + 9); FX0 = CN.GEO.face_x0; FW = W - FX0; ys, xs = np.nonzero(fgA > .5); bx0, by0, bx1, by1 = max(0, xs.min() - 4), max(0, ys.min() - 4), min(art.width, xs.max() + 5), min(art.height, ys.max() + 5)
    A = np.asarray(_subject_art(art).convert('RGB'), np.float32) / 255; al = np.clip((fgA[by0:by1, bx0:bx1] - .12) / .75, 0, 1); sub = A[by0:by1, bx0:bx1]
    sm = (sub * al[..., None]).reshape(-1, 3).sum(0) / max(float(al.sum()), 1.); hh_, ss_, vv_ = cv2.cvtColor(np.uint8([[np.clip(sm * 255, 0, 255)]]), cv2.COLOR_RGB2HSV)[0, 0] / np.array([1., 255., 255.]); hue = float(hh_) * 2
    glyph = None; tb = FOCUS.get('title') or []
    tlum = float((A * (glyph[..., None] if glyph is not None else 0)).sum() / max(float(glyph.sum() * 3), 1.)) if glyph is not None else .1
    bold = (glyph is not None and tlum > .55) or r.random() < .35
    G = np.array(hsv_to_rgb(hue, min(.75, .35 + .5 * ss_), .26 if bold else .92), np.float32) / 255 if bold else np.array([244, 238, 222], np.float32) / 255
    if not bold and ss_ < .12: G = np.array([244, 238, 222], np.float32) / 255
    ink = Image.new('RGB', (W, H), (255, 255, 255)); d = ImageDraw.Draw(ink); d.rectangle([119, 0, W, H], fill=BLACK); spine_classic(ink, d, m, st, pal)
    base = np.ones((H, FW, 3), np.float32) * G; lay = Image.new('RGBA', (FW, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay); code = vhs_code(m); fcode, _ = fit_font('bebas', code, FW * .95, 420, 120); tc = (G * 255 * (1.08 if bold else .93)).clip(0, 255).astype(int)
    ld.text((FW / 2, H * r.uniform(.34, .46)), code, font=fcode, fill=tuple(int(x_) for x_ in tc) + (255,), anchor='mm')                    # the giant tape code behind the subject (low contrast, printed in a tone of the ground)
    base = base * (1 - np.asarray(lay.split()[3], np.float32)[..., None] / 255) + np.asarray(lay.convert('RGB'), np.float32) / 255 * (np.asarray(lay.split()[3], np.float32)[..., None] / 255)
    cols = [hsv_to_rgb((hue + o) % 360, .88, .96) for o in (-36, -18, 0, 18, 36)]; ncol = r.choice([3, 4, 5]); cols = cols[(5 - ncol) // 2:(5 - ncol) // 2 + ncol]; kind = r.choice(['diag', 'horiz']); wid = r.uniform(18, 30)
    sh = FW * np.sin(np.deg2rad(40)) + H * np.cos(np.deg2rad(40)); p0 = (r.uniform(.45, .62) * H if kind == 'horiz' else r.uniform(.30, .50) * sh); Cp, cov = stripe_layer(FW, H, kind, cols, wid, 40, p0)
    base = base * (1 - cov[..., None]) + Cp
    scl = r.uniform(.70, .88) * H / sub.shape[0]; scl = min(scl, .98 * FW / sub.shape[1]); scl = max(scl, min(r.uniform(.5, .62) * H / sub.shape[0], 1.25 * FW / sub.shape[1]));
    sw_, sh_ = max(8, int(sub.shape[1] * scl)), max(8, int(sub.shape[0] * scl))
    S_rgb = cv2.resize(sub, (sw_, sh_), interpolation=cv2.INTER_CUBIC); S_a = cv2.resize(al, (sw_, sh_), interpolation=cv2.INTER_LINEAR)
    ox = int(FW / 2 - sw_ / 2 + r.uniform(-.08, .08) * FW); oy = int(H - sh_ + r.uniform(0, .05) * H)                                         # bleeds slightly off the foot
    Ca = np.zeros((H, FW), np.float32); Cr = np.zeros((H, FW, 3), np.float32); x0_, y0_ = max(ox, 0), max(oy, 0); x1_, y1_ = min(ox + sw_, FW), min(oy + sh_, H)
    Ca[y0_:y1_, x0_:x1_] = S_a[y0_ - oy:y1_ - oy, x0_ - ox:x1_ - ox]; Cr[y0_:y1_, x0_:x1_] = S_rgb[y0_ - oy:y1_ - oy, x0_ - ox:x1_ - ox]
    shd = cv2.GaussianBlur(np.roll(np.roll(Ca, 12, 0), 8, 1), (0, 0), 7) * (1 - Ca); base = base * (1 - .38 * shd[..., None])                       # soft shadow on the graphic
    pl = np.roll(np.roll(Ca, -4, 1), 3, 0); pl = np.clip(cv2.dilate(pl, np.ones((3, 3), np.uint8)) - Ca, 0, 1); pcol = np.asarray(hsv_to_rgb(hue, .72, .30 if not bold else .62), np.float32) / 255; pl = cv2.GaussianBlur(pl, (0, 0), 1.1); base = base * (1 - .62 * pl[..., None]) + pcol * .62 * pl[..., None]   # round 12 (owner: 'a greenish-blueish outline around the characters is not going to pass'): the offset plate is a DARK TONE OF THE FIGURE'S OWN HUE, soft, a printed shadow - never a fixed complementary spot colour (teal / pink)
    base = base * (1 - Ca[..., None]) + Cr * Ca[..., None]
    if glyph is not None and tb:                                                                                       # the baked title's own pixels, scaled up, in front at the top
        tx0, ty0, tx1, ty1 = min(b[0] for b in tb), min(b[1] for b in tb), max(b[2] for b in tb), max(b[3] for b in tb); tx0, ty0, tx1, ty1 = int(tx0), int(ty0), int(tx1), int(ty1); tc_ = A[ty0:ty1, tx0:tx1]; ta = glyph[ty0:ty1, tx0:tx1]
        k_ = min((FW - 60) / max(tx1 - tx0, 1), 1.7); tw_, th_ = int((tx1 - tx0) * k_), int((ty1 - ty0) * k_); tc2 = cv2.resize(tc_, (tw_, th_), interpolation=cv2.INTER_CUBIC); ta2 = cv2.resize(ta, (tw_, th_), interpolation=cv2.INTER_LINEAR); px_, py_ = int(FW / 2 - tw_ / 2), 40
        reg_ = base[py_:py_ + th_, px_:px_ + tw_]; hh2, ww2 = reg_.shape[:2]; base[py_:py_ + hh2, px_:px_ + ww2] = reg_ * (1 - ta2[:hh2, :ww2, None]) + tc2[:hh2, :ww2] * ta2[:hh2, :ww2, None]
    out = ink_treat(np.clip(base, 0, 1), n); paste_arr(ink, out, FX0, 0); d = ImageDraw.Draw(ink); LAYOUT['box'] = (FX0 + 6, 6, W - 6, H - 6); LAYOUT['cutposter'] = bold
    if ASSETS.get('logo') is not None or glyph is None:                                                                # real logo (else typeset) as the title, over the top of the graphic
        lg = ASSETS.get('logo') if ASSETS.get('logo') is not None else title_logo(m.title, MOOD_FONTS[mood_of(m)][1], FW - 70, 150, (20, 20, 22) if not bold else (244, 238, 220)); lgf = LG.fit(lg, FW - 70, 170); cx_, cy_ = FX0 + FW / 2, 48 + lgf.height / 2
        bgl = LG.bg_luminance(ink, (int(cx_ - lgf.width / 2), int(cy_ - lgf.height / 2), int(cx_ + lgf.width / 2), int(cy_ + lgf.height / 2))); put_logo(ink, LG.prepare(lgf, bgl, st.logo_mode or 'auto', cols[len(cols) // 2]), cx_, cy_, shadow=.3, blur=4, off=(2, 3)); reg('logo', (cx_ - lgf.width / 2, cy_ - lgf.height / 2, cx_ + lgf.width / 2, cy_ + lgf.height / 2))
    return ink
