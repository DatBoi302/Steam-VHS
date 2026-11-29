"""Family "arcs": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import numpy as np, cv2
from PIL import Image
import logo_engine as LG
import constraints as CN
from engine.state import ASSETS, LAYOUT
from engine.base import ImageDraw, W, H
from engine.draw import font, lum, spaced, swidth, fit_font, hsv_to_rgb
from engine.focus import _po, reg
from engine.parts import match_stripes, put_logo, tagtxt, tagline, ss_layer, put, paste_arr, stripe_set, vspine_text, window_art, rec_mins, MOOD_FONTS, mood_of

def build_arcs(art, m, st, pal, plan, n, seed):
    """rainbow-arc sleeve v3 (round 6 overhaul, PROTOTYPE): a 70s supergraphic - one fat rainbow band runs up the side of the cover, TURNS the corner round the picture and runs off the far edge; the picture panel is the innermost shape of that turn (one big rounded corner, white mat, soft shadow), title in the clear zone above the turn, format plate in the foot. Mirrored on half the seeds; band width, corner radius and panel top are seeded. (v2 - a fan of arcs behind an arch / round window + a corner echo - is in git before round 6)"""
    import random
    r = random.Random(seed * 131 + 59); fsub, fbig = MOOD_FONTS[mood_of(m)]; logo = ASSETS.get('logo'); cols = stripe_set(match_stripes(_po(st.stripes, r.choice(['rainbow', 'cool', 'sunset', 'muted', 'art'])), st, pal), pal); K = len(cols)
    h_, s_, v_ = cv2.cvtColor(np.uint8([[pal['raw_accent']]]), cv2.COLOR_RGB2HSV)[0, 0] / np.array([1., 255., 255.]); tint = hsv_to_rgb(float(h_) * 2, float(np.clip(s_ * .5, .12, .5)), .16)
    g0, g1 = r.choice([((226, 226, 224), (150, 152, 156)), ((240, 234, 222), (186, 176, 160)), ((60, 62, 68), (16, 16, 20)), (tuple(int(c * 1.5) for c in tint), tint), ((244, 232, 204), (222, 196, 150)), ((38, 44, 74), (12, 14, 30)), ((232, 214, 190), (196, 150, 120)), (tuple(int(c * 1.5) for c in tint), tint)]); dark = lum(g0) < .2; INK = (236, 230, 220) if dark else (58, 52, 54)                                      # softened inks: no pure black / white type on the sleeve        # v3: + warm cream, deep navy, clay, and the art-tinted ground twice (the two pale greys made most Arcs sleeves look washed out; they stay as two of eight)
    cols = [tuple(int(c * .90 + g * .10) for c, g in zip(cc, g1)) for cc in cols]                                        # the bands sit in the paper, a touch of the ground in every colour
    t = np.linspace(0, 1, H)[:, None, None]; base = (np.array(g0, np.float32) * (1 - t) + np.array(g1, np.float32) * t) * np.ones((1, W, 1), np.float32); base = base + (n.hf(99, .9)[..., None] - .5) * 10
    ink = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)); FX0 = CN.GEO.face_x0; FW = W - FX0; left = r.random() < .5                         # which foot corner the arcs rise from
    sw = r.choice([11, 13, 15]) if K <= 5 else r.choice([9, 11]); T = K * sw; R = r.choice([110, 140, 170]); x0, y0, x1, y1 = FX0 + 10 + T, r.choice([240, 254, 268]), W - 24, H - 66; ww, wh = x1 - x0, y1 - y0
    def bands(dd, k):
        for i, c in enumerate(cols): o = T - i * sw; dd.rounded_rectangle([(x0 - o) * k, (y0 - o) * k, (W + 400) * k, (H + 400) * k], (R + o) * k, fill=c + (255,))
        dd.rounded_rectangle([x0 * k, y0 * k, (W + 400) * k, (H + 400) * k], R * k, fill=(0, 0, 0, 0))
    lay = ss_layer(bands)
    def pm(w_, h_, R_):
        a = Image.new('L', (w_ * 3, h_ * 3), 0); ImageDraw.Draw(a).rounded_rectangle([0, 0, (w_ + R_ * 2) * 3, (h_ + R_ * 2) * 3], R_ * 3, fill=255); b = Image.new('L', (w_ * 3, h_ * 3), 0); ImageDraw.Draw(b).rounded_rectangle([0, 0, w_ * 3 - 1, h_ * 3 - 1], 60, fill=255)
        mk_ = Image.fromarray(np.minimum(np.asarray(a), np.asarray(b))).resize((w_, h_), Image.LANCZOS); return mk_ if left else mk_.transpose(Image.FLIP_LEFT_RIGHT)
    if not left: f_ = lay.crop((FX0, 0, W, H)).transpose(Image.FLIP_LEFT_RIGHT); lay = Image.new('RGBA', lay.size, (0, 0, 0, 0)); lay.paste(f_, (FX0, 0)); x0, x1 = FX0 + W - x1, FX0 + W - x0
    put(ink, lay); mat = pm(ww, wh, R); sh = np.zeros((H, W), np.float32); sh[y0 + 12:y0 + 12 + wh, x0 + 5:x0 + 5 + ww] = (np.asarray(mat, np.float32) / 255)[:H - y0 - 12, :W - x0 - 5]; sh = cv2.GaussianBlur(sh, (0, 0), 10); ink = Image.fromarray(np.clip(np.asarray(ink, np.float32) * (1 - .36 * sh[..., None]), 0, 255).astype(np.uint8))
    ink.paste(Image.new('RGB', (ww, wh), (246, 242, 232)), (x0, y0), mat); paste_arr(ink, window_art(art, ww - 18, wh - 18, n, seed), x0 + 9, y0 + 9, pm(ww - 18, wh - 18, R - 9)); LAYOUT['no_ribbon'] = True; LAYOUT['win'] = (x0 - T if left else x0, y0 - T, x1 if left else x1 + T, y1); LAYOUT['box'] = (x0 + 16, y0 + 16 + int(R * .42), x1 - 16, y1 - 16)
    d = ImageDraw.Draw(ink); zone_ = y0 - T - 14; Ht = int(np.clip(zone_ - 24 - 52, 62, 104)); lgA = LG.fit(logo, FW - 70, Ht + 16) if (ASSETS.get('_lt') and logo is not None) else None          # round 7 (owner): the title takes the room above the band's turn (it was a fixed 62-78 px)
    tt_ = m.title.upper(); ftt_ = None if lgA is not None else fit_font('mont9', tt_, FW - 80, Ht, 24, 2)[0]; tw_ = lgA.width if lgA is not None else swidth(tt_, ftt_, 2)
    se_ = 6; Re_ = 24 + K * se_; free_ = FW / 2 - tw_ / 2; sh_ = float(np.clip(min(Re_ + 14 - free_, free_ - 22), 0, 30)); hx_ = FX0 + FW / 2 + (-sh_ if left else sh_)                        # a title too wide for the corner echo slides (as a block) away from it
    ty = 30 + Ht / 2; sy_ = ty + Ht / 2 + 14; tgy_ = sy_ + 24; reg('text', (FX0 + 14, 24, W - 14, tgy_ + 8))
    if lgA is not None: put_logo(ink, LG.spine_ready(lgA, lum(g0), INK), hx_, ty, shadow=0)
    else: spaced(d, (hx_, ty), tt_, ftt_, INK, 2, 'm')
    ex_ = W if left else FX0                                                                                                    # the corner echo: the band's turn answered in small at the free top corner (v2 had one), only where it clears the title
    if free_ + sh_ > Re_ + 14:
        def echo(dd, k):
            for i, c in enumerate(cols): o = Re_ - i * se_; dd.ellipse([(ex_ - o) * k, -o * k, (ex_ + o) * k, o * k], fill=c + (255,))
            dd.ellipse([(ex_ - 24) * k, -24 * k, (ex_ + 24) * k, 24 * k], fill=tuple(int(c) for c in g0) + (255,))
        put(ink, ss_layer(echo)); d = ImageDraw.Draw(ink)
    for i, c in enumerate(cols): d.rectangle([hx_ - K * 22 + i * 44, sy_, hx_ - K * 22 + (i + 1) * 44 - 4, sy_ + 5], fill=c)
    s_t, _ = tagline(m, 360, 22, 13); spaced(d, (hx_, tgy_), tagtxt(m, s_t, font('mont5', 14), 380, 4), font('mont5', 14), INK, 4, 'm')
    px_ = W - 26 - 128 if left else FX0 + 26; py_ = H - 52; pw_ = 128
    d.rounded_rectangle([px_, py_, px_ + pw_, py_ + 38], 10, outline=INK, width=2); spaced(d, (px_ + pw_ / 2, py_ + 14), 'HI-FI  STEREO', font('mont9', 12), INK, 2, 'm'); spaced(d, (px_ + pw_ / 2, py_ + 28), f'{rec_mins(m)} MIN  *  HQ', font('mont5', 11), tuple(int(c * .6 + g * .4) for c, g in zip(INK, g0)), 2, 'm')
    d.rectangle([0, 0, 119, H], fill=tuple(int(c * .97) for c in g0)); sb = np.asarray(ink, np.float32); sb[:, :119] += (n.hf(97, .8)[:, :119, None] - .5) * 10; ink = Image.fromarray(np.clip(sb, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(ink)
    for i, c in enumerate(cols): d.rectangle([0, 24 + i * 11, 111, 24 + (i + 1) * 11 - 1], fill=c)
    d.rectangle([116, 0, 119, H], fill=(90, 90, 94)); vspine_text(ink, m.title.upper() if r.random() < .5 else m.title, 'mont5', 54, 22, INK, 58, 450, 640, 1)
    LAYOUT['vhs_rect'] = (18, 800, 98, 852); put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([18 * k, 800 * k, 98 * k, 852 * k], 8 * k, outline=INK + (255,), width=int(2.6 * k)))); d = ImageDraw.Draw(ink); d.text((58, 826), 'VHS', font=font('mont9', 28), fill=INK, anchor='mm')
    spaced(d, (58, 872), f'{rec_mins(m)} MIN', font('mont7', 13), INK, 2, 'm'); return ink
