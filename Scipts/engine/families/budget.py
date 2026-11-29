"""Family "budget": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import zlib
import numpy as np, cv2
from PIL import Image
import logo_engine as LG
from engine.state import ASSETS, LAYOUT
from engine.base import ImageDraw, W, H, BLACK
from engine.draw import font, spaced, fit_font, ellipsize, hsv_to_rgb, hue_stats
from engine.focus import reg
from engine.art_look import ink_treat
from engine.parts import initials, credit, one_colour_ink, find_logo, crop_window, wrap2, barcode, vspine_text, hero_window, hero_ok

def duo_map(A, hue):
    L = A.mean(2); lo, hi = np.percentile(L, 1), np.percentile(L, 99.5); t = np.clip((L - lo) / max(hi - lo, 1e-3), 0, 1) ** .85
    c = np.array(hsv_to_rgb(hue, .92, 1.0), np.float32) / 255
    return t[..., None] * c + (1 - t[..., None]) * c * .05

def paste_tint(ink, alpha, color, x, y):
    layer = Image.new('RGB', (alpha.shape[1], alpha.shape[0]), color); ink.paste(layer, (int(x), int(y)), Image.fromarray((np.clip(alpha, 0, 1) * 255).astype(np.uint8)))

BUDGET_LOGO_FLOOR = .22; BUDGET_LOGO_GAMMA = 1.6      # darkest shade of the ink a multi-tone logo may fall to, and how fast it falls (LT82 / LT83)
def _paste_ink_logo(ink, rl, al, ac, x, y):
    """LT82 / LT83: a multi-tone logo (Team Fortress 2: white lettering on an orange extrusion; Tropico 4: a glowing sun behind silver letters) printed in ONE ink by flooding its alpha became a solid blob. LG.recolor keeps the light-dark structure of the logo inside the ink; a flat logo still prints as a flat tint"""
    if LG.logo_stats(rl)['tone_sd'] <= .2: return paste_tint(ink, al, ac, x, y)
    rg = np.asarray(LG.plates(rl).convert('RGBA').resize((al.shape[1], al.shape[0]), Image.LANCZOS), np.float32); w_ = rg[..., 3] > 40
    L = (rg[..., :3] / 255. * np.array([.2126, .7152, .0722], np.float32)).sum(2)
    if w_.sum() < 50: return paste_tint(ink, al, ac, x, y)
    lo, hi = np.percentile(L[w_], (8, 92)); Ln = np.clip((L - lo) / (hi - lo + 1e-3), 0, 1) ** BUDGET_LOGO_GAMMA      # the letters stay the full ink, the extrusion / glow / sun falls to a dark shade of it
    c = np.array(ac, np.float32); out = c[None, None, :] * (BUDGET_LOGO_FLOOR + (1 - BUDGET_LOGO_FLOOR) * Ln[..., None]); a_ = Image.fromarray((np.clip(al, 0, 1) * 255).astype(np.uint8)); ink.paste(Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)), (int(x), int(y)), a_)

def build_budget(art, m, st, pal, plan, n, seed):
    """one-colour black budget release (Helldivers After refs): slogan header, framed window crop, re-inked wordmark, accent spine."""
    hue, conc, msat = hue_stats(art); duo = st.duo if st.duo is not None else (conc > .80 and msat > .30)
    ac = one_colour_ink(hue); LAYOUT['label_ink'] = ac; ink = Image.new('RGB', (W, H), BLACK); d = ImageDraw.Draw(ink); logo = find_logo(art)            # (round 12: the face's symbols print in the same single ink as its lettering)
    # spine
    d.ellipse([27, 22, 89, 84], outline=ac, width=4); d.ellipse([34, 29, 82, 77], outline=ac, width=1); d.text((58, 54), initials(m.title), font=font('black', 22), fill=ac, anchor='mm')
    LAYOUT['vhs_rect'] = (22, 788, 94, 820); d.rectangle([22, 788, 94, 820], outline=ac, width=2); spaced(d, (58, 804), 'VHS', font('black', 18), ac, 2, 'm'); barcode(d, 22, 834, 72, 36, ac, zlib.crc32(m.title.encode()))
    # slogan
    cands_ = ([m.slogan] if m.slogan else []) + [' '.join(m.tags[:k_]) for k_ in (2, 1) if m.tags]; slogan, f = '', None          # the header never runs to the cover's edge: the first line that fits at a readable size, else the shortest one cut on a word
    for c_ in cands_:
        f_, ok_ = fit_font('black', c_.upper(), 410, 46, 22)
        if ok_: slogan, f = c_.upper(), f_; break
    LAYOUT['tags_printed'] = bool(slogan)      # LT78: the header already says the tags / slogan, so the tag band is not drawn again under it
    if f is None: slogan = ellipsize((cands_[-1] if cands_ else 'VHS').upper(), font('black', 22), 410); f = font('black', 22)
    d.text((362, 52), slogan, font=f, fill=ac, anchor='mm')
    # window
    y0, y1 = 88, 690; rg = (0, art.height)
    if logo: rg = (logo['box'][3] + 6, art.height) if logo['where'] == 'top' else (0, logo['box'][1] - 6)
    asp = float(np.clip((art.width) / max(rg[1] - rg[0], 1), .56, .74)); wh = y1 - y0; ww = int(wh * asp)
    rl, rh = ASSETS.get('logo'), ASSETS.get('hero'); use_real = bool(rl is not None and rh is not None and hero_ok(hero_window(rh, 400, 400)))
    real_logo_only = rl is not None and not use_real                                      # an official logo but no usable hero: the logo still beats a wordmark cut out of the capsule (which comes out as blobs)
    _lt0 = ASSETS.get('_lt'); ASSETS['_lt'] = bool(_lt0 or use_real or real_logo_only)                    # the face prints the official logo: the spine does too (the same title style on both)
    _mono0 = ASSETS.get('_mono'); ASSETS['_mono'] = True                                                 # one-colour family: the spine logo is printed in the same single ink as the face wordmark (Hades: red/white spine vs yellow face)
    vspine_text(ink, m.title, 'black', 62, 24, ac, 58, 440, 560, 0); ASSETS['_lt'] = _lt0; ASSETS['_mono'] = _mono0
    if real_logo_only: logo = None; rg = (0, art.height)
    if use_real: LAYOUT['hero_used'] = True; win = crop_window(rh, 0, rh.height, asp).resize((ww, wh), Image.LANCZOS); art_for_hue = rh                    # title-free key art + the official logo as the one-colour wordmark
    else: win = crop_window(art, rg[0], rg[1], asp).resize((ww, wh), Image.LANCZOS)
    A = np.asarray(win, np.float32) / 255
    if duo: A = duo_map(A, hue)
    A = ink_treat(A, n, strong=duo); wx = 362 - ww // 2
    if not duo: d.rectangle([wx - 8, y0 - 8, wx + ww + 7, y1 + 7], fill=ac); d.rectangle([wx - 3, y0 - 3, wx + ww + 2, y1 + 2], fill=BLACK)
    ink.paste(Image.fromarray((A * 255).astype(np.uint8)), (wx, y0))
    # wordmark zone
    if use_real:
        al = np.asarray(rl.split()[3], np.float32) / 255; sc = min(430 / al.shape[1], 160 / al.shape[0]); al = cv2.resize(al, (max(1, int(al.shape[1] * sc)), max(1, int(al.shape[0] * sc))), interpolation=cv2.INTER_AREA); reg('logo', (362 - al.shape[1] / 2, 790 - al.shape[0] / 2, 362 + al.shape[1] / 2, 790 + al.shape[0] / 2)); (_paste_ink_logo(ink, rl, al, ac, 362 - al.shape[1] / 2, 790 - al.shape[0] / 2) if not LG.mixed(rl) else ink.paste(rl.resize((al.shape[1], al.shape[0]), Image.LANCZOS).convert('RGB'), (int(362 - al.shape[1] / 2), int(790 - al.shape[0] / 2)), rl.resize((al.shape[1], al.shape[0]), Image.LANCZOS).split()[3]))   # a multi-colour logo (LEGO's red tile) keeps its colours instead of flooding into one block
    elif real_logo_only:
        al = np.asarray(rl.split()[3], np.float32) / 255; sc = min(430 / al.shape[1], 160 / al.shape[0]); al = cv2.resize(al, (max(1, int(al.shape[1] * sc)), max(1, int(al.shape[0] * sc))), interpolation=cv2.INTER_AREA); reg('logo', (362 - al.shape[1] / 2, 790 - al.shape[0] / 2, 362 + al.shape[1] / 2, 790 + al.shape[0] / 2)); _paste_ink_logo(ink, rl, al, ac, 362 - al.shape[1] / 2, 790 - al.shape[0] / 2)
    elif logo:
        al = logo['alpha']; sc = min(430 / al.shape[1], 160 / al.shape[0]); al = cv2.resize(al, (int(al.shape[1] * sc), int(al.shape[0] * sc)), interpolation=cv2.INTER_AREA)
        reg('logo', (362 - al.shape[1] / 2, 790 - al.shape[0] / 2, 362 + al.shape[1] / 2, 790 + al.shape[0] / 2)); paste_tint(ink, al, ac, 362 - al.shape[1] / 2, 790 - al.shape[0] / 2)
    else:
        ls, f = wrap2(m.title.upper(), 'black', 430, 76, 26)
        if len(ls) > 1 and f.size > 58: f = font('black', 58)                                  # LT37: two 76 px lines overran the band and the lower rule struck through the second line
        lh = int(f.size * 1.02); ty = 790 - (len(ls) - 1) * lh / 2
        for i, l in enumerate(ls): d.text((362, ty + i * lh), l, font=f, fill=ac, anchor='mm')
        reg('title', (362 - 215, ty - lh / 2, 362 + 215, ty + (len(ls) - .5) * lh)); yb = ty + (len(ls) - 1) * lh + f.size * .62; d.rectangle([150, yb, 574, yb + 3], fill=ac); d.rectangle([150, 706, 574, 709], fill=ac)
    ct, f3 = credit(m, 430, 12, 9, 3); spaced(d, (362, 876), ct, f3, tuple(int(c * .6) for c in ac), 3, 'm')
    LAYOUT['box'] = (wx, y0, wx + ww, y1); return ink
