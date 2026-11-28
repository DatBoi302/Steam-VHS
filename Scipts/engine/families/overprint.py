"""Family "overprint": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import numpy as np, cv2
from PIL import Image, ImageFilter
import logo_engine as LG
import constraints as CN
from engine.state import ASSETS, FOCUS, LAYOUT
from engine.base import ImageDraw, W, H, yy
from engine.draw import font, lum, spaced, swidth, fit_font
from engine.focus import _po, _area, _ov, stamp
from engine.art_look import ink_treat
from engine.parts import (
    put_logo, reg_spine_title, wide_art, is_wide, ss_layer, put, frosted_spine, logo_title, window_art, MOOD_FONTS, mood_of, hero_window, hero_ok,
    dominant_hue_colour, make_emblem)

def _title_free_pic(w, h, seed):
    """will window_art() use the title-free key art (not the capsule with its baked title) for a w x h window?"""
    hero = ASSETS.get('hero')
    if not (ASSETS.get('_lt') and hero is not None): return False
    try: return hero_ok(hero_window(hero, w, h, seed))
    except Exception: return False

# ---------------------------------------------------------------- overprint (Mini Motorways reference): the user's artwork stays whole; only a vertical title, emblem and VHS mark are printed on it
def left_content(A, w=120):
    """how much 'design' (edges / text) sits in the leftmost w px, relative to the rest of the picture. >1.1 = the left strip carries real content"""
    g = cv2.GaussianBlur(cv2.cvtColor((np.clip(A, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 1.0); e = np.abs(cv2.Sobel(g, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(g, cv2.CV_32F, 0, 1))
    return float(e[:, :w].mean() / (e[:, w:].mean() + 1e-3))

def build_overprint(art, m, st, pal, plan, n, seed):
    """the picture IS the cover (artwork already designed, e.g. a SteamGridDB pick) and stays WHOLE. layouts:
       inset : artwork scaled to the right 480 px (nothing hidden, vertical room invented), a real spine strip beside it            [default]
       bleed : artwork full 600 px, type printed straight on its left edge, no strip. Only when that edge is quiet (low design content)
    strip looks (inset): dark | tint | paper | glass"""
    import random
    r = random.Random(seed * 97 + 41); logo = ASSETS.get('logo'); fsub, fbig = MOOD_FONTS[mood_of(m)]; SPW = 120
    full = np.asarray(art.resize((W, H), Image.LANCZOS), np.float32) / 255 if not is_wide(art) else None
    quiet = full is not None and left_content(full) < .55 and abs(W * art.height / art.width - H) < 40
    if quiet and any(b_[0] < SPW + 10 and b_[2] > 20 and _ov(b_, (0, 0, SPW + 10, art.height)) > .02 * _area(b_) for b_ in (FOCUS.get('title') or []) for b_ in [tuple(c_ * W / art.width if i_ % 2 == 0 else c_ * H / art.height for i_, c_ in enumerate(b_))]): quiet = False          # a baked title running into the strip's 120 px would be sliced by the spine (The Finals: 'HE FINALS')
    layout = _po(st.overprint_layout, 'bleed' if (r.random() < .6 and quiet) else 'inset')
    mode = _po(st.strip, r.choice(['dark', 'dark', 'tint', 'paper', 'glass']))
    if layout == 'bleed' and not quiet: layout = 'inset'                # never print on an edge that carries the picture's own design or r.choice(['dark', 'dark', 'tint', 'paper', 'glass'])
    FW = W - SPW
    if layout == 'bleed': A = ink_treat(full, n)
    else: A = np.concatenate([np.zeros((H, SPW, 3), np.float32), window_art(art, FW, H, n, seed)], 1) if not is_wide(art) else np.concatenate([np.zeros((H, SPW, 3), np.float32), wide_art(art, FW, H, n, seed)], 1)
    if layout == 'inset':
        pic = A[:, SPW:]; c = dominant_hue_colour(pic)
        if mode == 'dark': P = np.zeros((H, SPW, 3), np.float32) + np.array([20, 18, 20], np.float32) / 255
        elif mode == 'tint': P = np.zeros((H, SPW, 3), np.float32) + np.clip(np.array(c, np.float32) * .34 + .04, 0, 1)
        elif mode == 'paper': P = np.zeros((H, SPW, 3), np.float32) + np.array([232, 224, 200], np.float32) / 255
        else: P = frosted_spine(np.concatenate([pic[:, :SPW + 10]] * 1, 1)[:, :SPW], 10, target=.26); P = P * (.33 / np.maximum(P.max(2, keepdims=True), .33)) ** 1.0      # a frosted panel is a flat mid-dark tone: no bright smear from a baked title's first letter (it swallowed Undertale's spine title)
        xs = np.linspace(0, 1, SPW)[None, :, None]; P = np.clip(P * (.95 + .08 * np.sin(xs * np.pi)) + (n.hf(94, .8)[:, :SPW, None] - .5) * .04, 0, 1); A[:, :SPW] = P
        TXC = (28, 24, 26) if mode == 'paper' else (248, 244, 232)
    else:
        TXC = (250, 248, 242) if float(A[:, :60].mean()) < .5 else (24, 22, 24)
        if TXC[0] > 200:                                                                                                 # light type on the picture's own left edge: bright detail there (Undertale's baked title row) would swallow letters; a soft scrim pulls just those spots down
            lm_ = cv2.GaussianBlur(A[:, :SPW].mean(2), (0, 0), 10); A[:, :SPW] *= (1 - .88 * np.clip((lm_ - .24) / .22, 0, 1))[..., None]
    ink = Image.fromarray((np.clip(A, 0, 1) * 255).astype(np.uint8)); d = ImageDraw.Draw(ink); cx = 58 if layout == 'inset' else 36; sh = (layout == 'bleed')
    if layout == 'inset': d.line([SPW, 0, SPW, H], fill=(0, 0, 0), width=2); d.line([SPW + 2, 0, SPW + 2, H], fill=(236, 230, 214), width=1)
    esz = 56 if layout == 'inset' else 40; em = make_emblem(art, m, st.emblem_src or 'auto', esz); ink.paste(em.convert('RGB'), (cx - esz // 2, 24), em.split()[3]); LAYOUT.setdefault('emb', []).append(((cx - esz // 2, 24)[0], (cx - esz // 2, 24)[1], (cx - esz // 2, 24)[0] + em.width, (cx - esz // 2, 24)[1] + em.height)); put(ink, ss_layer(lambda dd, k: dd.ellipse([(cx - esz // 2 - 3) * k, 21 * k, (cx + esz // 2 + 3) * k, (24 + esz + 3) * k], outline=TXC + (255,), width=int(2.2 * k)))); d = ImageDraw.Draw(ink)
    top_y, bot_y = 24 + esz + 28, 758; thick = CN.GEO.spine_label_w if layout == 'inset' else 44
    if logo is not None and logo.width / logo.height >= 2.6:
        sl, rot = LG.fit_spine(LG.crisp(logo), bot_y - top_y, thick); sl = LG.spine_ready(sl, LG.bg_luminance(ink, (int(cx - thick / 2), top_y, int(cx + thick / 2), bot_y)), TXC, ground=LG.bg_color(ink, (int(cx - thick / 2), top_y, int(cx + thick / 2), bot_y)))          # round 12 (Cyberpunk): the REAL ground under the logo, and no baked glow (a yellow logo on a yellow spine was darkened for a white ground and printed with a black halo)
        if sh: put_logo(ink, sl, cx, (top_y + bot_y) / 2, shadow=.75 if lum(TXC) > .4 else 0., blur=4, off=(2, 3))
        else: stamp(ink, sl.convert('RGB'), (int(cx - sl.width / 2), int((top_y + bot_y) / 2 - sl.height / 2)), 'spine logo', sl.split()[3], panel='spine')
    else:
        f, _ = fit_font(fbig, m.title, bot_y - top_y, 74 if layout == 'inset' else 40, 22, 1); T = Image.new('RGBA', (int(swidth(m.title, f, 1)) + 10, f.size + 24), (0, 0, 0, 0)); spaced(ImageDraw.Draw(T), (5, (f.size + 24) // 2), m.title, f, TXC + (255,), 1); T = T.rotate(-90, expand=True)
        if sh:
            sm_ = Image.new('L', T.size, 0); sm_.paste(T.split()[3]); sm_ = sm_.filter(ImageFilter.GaussianBlur(4)).point(lambda v_: int(v_ * .75)); ink.paste(Image.new('RGB', T.size, (0, 0, 0)), (int(cx - T.width / 2) + 2, int((top_y + bot_y) / 2 - T.height / 2) + 3), sm_)
        reg_spine_title(T, int(cx - T.width / 2), int((top_y + bot_y) / 2 - T.height / 2)); ink.paste(Image.new('RGB', T.size, TXC), (int(cx - T.width / 2), int((top_y + bot_y) / 2 - T.height / 2)), T.split()[3])
    bw = 72 if layout == 'inset' else 56
    d = ImageDraw.Draw(ink); put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([(cx - bw / 2) * k, 800 * k, (cx + bw / 2) * k, 846 * k], 6 * k, outline=TXC + (255,), width=int(2.4 * k)))); d = ImageDraw.Draw(ink)
    LAYOUT['vhs_rect'] = (cx - bw / 2, 800, cx + bw / 2, 846); d.text((cx, 824), 'VHS', font=font('bebas', 34 if layout == 'inset' else 28), fill=TXC, anchor='mm')
    if layout == 'inset': spaced(d, (cx, 866), 'HI-FI STEREO', font('semi', 10), TXC, 1, 'm')
    if ASSETS.get('_lt') and ASSETS.get('logo') is not None and ((layout == 'inset' and _title_free_pic(FW, H, seed)) or not FOCUS.get('title')):          # (bleed prints the capsule itself, baked title and all) the picture carries no title of its own (title-free hero / nothing detected): print the real logo on the foot, over a soft dark gradient
        x0_ = (SPW + 24) if layout == 'inset' else 76; ga = np.asarray(ink, np.float32); fy = np.clip((yy[:, :1] - (H - 250)) / 250, 0, 1)[..., None] ** 1.4; ga[:, x0_ - 24:] *= (1 - .62 * fy); ink = Image.fromarray(np.clip(ga, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(ink)
        logo_title(ink, st, x0_, W - 26, H - 112, 112, (250, 246, 236), .15, False, .75)
    LAYOUT['box'] = ((SPW + 14) if layout == 'inset' else 70, 14, W - 14, H - 14); return ink
