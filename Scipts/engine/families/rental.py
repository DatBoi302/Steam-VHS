"""Family "rental": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import numpy as np
from PIL import Image
import logo_engine as LG
import constraints as CN
from engine.state import ASSETS, LAYOUT
from engine.base import ImageDraw, W, H, FRONT0
from engine.draw import font, lum, spaced, fit_font, fit_name
from engine.focus import _po, title_free, reg
from engine.parts import put_logo, catno, credit, ss_layer, put, paste_arr, ell, vspine_text, MOOD_FONTS, mood_of, front_art, overlay_logo, paper_ground

def circle_crop(img, cx, cy, size, out):
    s = int(img.width * size); box = (int(cx * img.width - s / 2), int(cy * img.height - s / 2), int(cx * img.width + s / 2), int(cy * img.height + s / 2))
    box = (max(0, min(img.width - s, box[0])), max(0, min(img.height - s, box[1])), 0, 0); box = (box[0], box[1], box[0] + s, box[1] + s)
    c = img.crop(box).resize((out * 3, out * 3), Image.LANCZOS); mk = Image.new('L', c.size, 0); ImageDraw.Draw(mk).ellipse([0, 0, c.width - 1, c.height - 1], fill=255)
    c.putalpha(mk); return c.resize((out, out), Image.LANCZOS)

def label_box(ink, box, text, fkey, fg, bg, line, size=None, double=True, sp=3):
    x0, y0, x1, y1 = box; d = ImageDraw.Draw(ink); d.rectangle([x0, y0, x1, y1], fill=bg)
    if x0 >= FRONT0: reg('label box', box)
    d.rectangle([x0, y0, x1, y1], outline=line, width=3)
    if double: d.rectangle([x0 + 6, y0 + 6, x1 - 6, y1 - 6], outline=line, width=1)
    f, _ = fit_font(fkey, text, (x1 - x0) - 26, size or (y1 - y0 - 18), 10, sp); spaced(d, ((x0 + x1) / 2, (y0 + y1) / 2 + 1), text, f, fg, sp, 'm')

def build_rental(art, m, st, pal, plan, n, seed):
    """TSR-style rental sleeve: aged parchment or black card, ruled double border, RENTAL label boxes, framed picture window (or big logo + round art badge), red VHS spine blocks"""
    import random
    r = random.Random(seed * 53 + 17); logo = ASSETS.get('logo'); hero = ASSETS.get('hero'); mood = mood_of(m); fsub, fbig = MOOD_FONTS[mood]
    scheme = _po(st.ground, r.choice(['parchment', 'black', 'black']), ('parchment', 'black')); dv_ = r.choices(['window', 'badge'], [.72, .28])[0]; variant = dv_ if (logo is not None and (hero is not None or title_free(art))) else 'window'            # v3: the badge variant needs the logo, not the hero
    mark = r.choice(['TSR VHS', 'TSR VHS', 'VHS']); foot = r.choice(['VHS FORMAT', 'VIDEOCASSETTE', 'HI-FI STEREO']); lbl_top = r.choice(['RENTAL', 'RENTAL', 'RENTAL', 'VIDEOCASSETTE']); lbl_bot = r.choice(['RENTAL', 'RENTAL', 'VHS FORMAT'])
    if lbl_bot == foot: foot = 'HI-FI STEREO' if foot != 'HI-FI STEREO' else 'VIDEOCASSETTE'                       # the same words must not print twice on one sleeve
    if scheme == 'parchment': BG, INK, RED, CARD = (212, 186, 138), (44, 30, 20), (168, 44, 38), (232, 214, 170)
    else: BG, INK, RED, CARD = (14, 14, 14), (236, 226, 200), (172, 50, 40), (206, 194, 160)
    ink = paper_ground(n, BG); d = ImageDraw.Draw(ink); FX0 = CN.GEO.face_x0; FW = W - FX0
    # ---- ruled border
    def rules(dd, k):
        dd.rectangle([(FX0 + 10) * k, 10 * k, (W - 10) * k, (H - 10) * k], outline=INK + (255,), width=int(3 * k)); dd.rectangle([(FX0 + 17) * k, 17 * k, (W - 17) * k, (H - 17) * k], outline=INK + (255,), width=int(1 * k))
    put(ink, ss_layer(rules)); d = ImageDraw.Draw(ink)
    top_lbl = (FX0 + 24, 28, W - 26, 80) if r.random() < .5 else (W - 26 - 190, 28, W - 26, 80)
    label_box(ink, top_lbl, lbl_top, 'black', INK if scheme == 'parchment' else BG, CARD, INK if scheme == 'parchment' else BG, 40)
    bx0, by0 = FX0 + 28, 100; bw, bh = FW - 56, 640; LAYOUT['no_ribbon'] = True; LAYOUT['box'] = (bx0, by0, bx0 + bw, by0 + bh)
    if variant == 'window':
        A, use_lg, lg = front_art(art, hero, logo, m, st, n, seed, bw, bh, fbig)
        rnd = _po(st.round_window, r.random() < .45); rad = r.choice([22, 34, 48])
        if use_lg and lg is not None: overlay_logo(ink, A, bx0, by0, lg, st.logo_mode or 'auto', RED, bw, None); A = np.asarray(ink.crop((bx0, by0, bx0 + bw, by0 + bh)), np.float32) / 255
        if rnd:
            mk = Image.new('L', (bw * 3, bh * 3), 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, bw * 3 - 1, bh * 3 - 1], rad * 3, fill=255); mk = mk.resize((bw, bh), Image.LANCZOS)
            ink.paste(Image.new('RGB', (bw + 16, bh + 16), CARD), (bx0 - 8, by0 - 8)); paste_arr(ink, A, bx0, by0, mk)
            put(ink, ss_layer(lambda dd, k: (dd.rounded_rectangle([(bx0 - 4) * k, (by0 - 4) * k, (bx0 + bw + 4) * k, (by0 + bh + 4) * k], (rad + 4) * k, outline=INK + (255,), width=int(3 * k)))))
        else:
            paste_arr(ink, A, bx0, by0)
            put(ink, ss_layer(lambda dd, k: (dd.rectangle([(bx0 - 4) * k, (by0 - 4) * k, (bx0 + bw + 4) * k, (by0 + bh + 4) * k], outline=INK + (255,), width=int(3 * k)))))
    else:       # badge: big logo on the card + round crop of the art
        lg = logo; lgf = LG.fit(lg, bw - 20, 170); bgl = lum(BG); lgp = LG.prepare(lgf, bgl, 'auto', RED); put_logo(ink, lgp, bx0 + bw / 2, by0 + 20 + lgf.height / 2, shadow=0)
        dia = min(bw - 30, bh - lgf.height - 80); cc = circle_crop(hero, .5, .5, .9 * hero.height / hero.width, dia) if hero is not None else circle_crop(art, .5, .42, .8, dia); cy_ = by0 + lgf.height + 60 + dia / 2
        put(ink, ss_layer(lambda dd, k: (dd.ellipse([(bx0 + bw / 2 - dia / 2 - 10) * k, (cy_ - dia / 2 - 10) * k, (bx0 + bw / 2 + dia / 2 + 10) * k, (cy_ + dia / 2 + 10) * k], fill=CARD + (255,), outline=INK + (255,), width=int(3 * k))))); ink.paste(cc.convert('RGB'), (int(bx0 + bw / 2 - dia / 2), int(cy_ - dia / 2)), cc.split()[3]); d = ImageDraw.Draw(ink)
    d = ImageDraw.Draw(ink)
    label_box(ink, (FX0 + 24, 770, FX0 + 24 + 190, 822), lbl_bot, 'black', INK if scheme == 'parchment' else BG, CARD, INK if scheme == 'parchment' else BG, 38)
    d.rectangle([W - 26 - 210, 770, W - 26, 822], outline=INK, width=3); fs, _ = fit_font('semi', foot, 190, 26, 11, 3); spaced(d, (W - 26 - 105, 797), foot, fs, INK, 3, 'm')
    ct, fc = credit(m, 430, 14, 9, 2); spaced(d, (FX0 + FW / 2, 850), ell(ct, fc, 430, 2), fc, INK, 2, 'm')
    # ---- spine
    d.rectangle([119, 0, 122, H], fill=INK if scheme == 'black' else (70, 50, 30))
    mk = (15, 18, 101, 80); d.rectangle(list(mk), fill=RED); fm, _ = fit_font('black', 'TSR', 70, 30, 10, 2)                      # round 12 (owner: 'is the rental spine centred?'): the red blocks sat 1-4 px left of the 58 px axis every other spine print uses; all three are centred on it now
    if mark == 'TSR VHS': spaced(d, (58, 36), 'TSR', fm, (250, 240, 222), 2, 'm'); spaced(d, (58, 64), 'VHS', font('black', 24), (250, 240, 222), 2, 'm')
    else: spaced(d, (58, 49), 'VHS', font('black', 30), (250, 240, 222), 2, 'm')
    tc = INK if scheme == 'parchment' else CARD
    if logo is not None:
        sl, rot = LG.fit_spine(logo, 470, 84); sl = LG.spine_ready(sl, lum(BG), tc, st.logo_mode, RED)
        ink.paste(sl.convert('RGB'), (int(58 - sl.width / 2), int(360 - sl.height / 2)), sl.split()[3])
    else: vspine_text(ink, m.title, fbig, 78, 26, tc, 58, 360, 470)
    stud = (m.publisher or m.dev).upper(); fz, stud = fit_name('semi', stud, 90, 16, 9, 1); spaced(d, (58, 628), ell(stud, fz, 92, 1), fz, tc, 1, 'm')
    label_box(ink, (15, 660, 101, 724), 'RENTAL', 'black', (250, 240, 222), RED, tc, 26, double=False, sp=1)
    d.line([20, 748, 96, 748], fill=tc, width=2); spaced(d, (58, 768), str(m.year), font('bebas', 26), tc, 2, 'm'); spaced(d, (58, 788), catno(m), font('med', 13), tc, 1, 'm')
    LAYOUT['vhs_rect'] = (15, 806, 101, 868); d.rectangle([15, 806, 101, 868], fill=RED); d.rectangle([21, 812, 95, 862], outline=(250, 240, 222), width=2); spaced(d, (58, 837), 'VHS', font('black', 30), (250, 240, 222), 2, 'm'); return ink
