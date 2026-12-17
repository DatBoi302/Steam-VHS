"""Family "colorspine": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import zlib
import numpy as np, cv2
from PIL import Image
import logo_engine as LG
import constraints as CN
from engine.state import ASSETS, LAYOUT
from engine.base import ImageDraw, W, H
from engine.draw import font, lum, spaced, fit_name, hsv_to_rgb
from engine.focus import _po, PRINT, stamp
from engine.parts import catno, credit, barcode, ss_layer, put, paste_arr, ell, vspine_text, MOOD_FONTS, mood_of, soft_spine_colour, front_art, overlay_logo
from engine.labels import rating_box

def spine_colour(art, pal, soft=False):
    """a saturated, mid-dark spine colour taken from the art's own accent"""
    if soft: return soft_spine_colour(np.asarray(art.convert('RGB').resize((96, 144)), np.float32) / 255)
    h, s, v_ = cv2.cvtColor(np.uint8([[pal['raw_accent']]]), cv2.COLOR_RGB2HSV)[0, 0] / np.array([1., 255., 255.])
    return hsv_to_rgb(float(h) * 2, float(np.clip(s * 1.15, .5, .9)), float(np.clip(v_ * 1.05, .42, .78)))

def build_colorspine(art, m, st, pal, plan, n, seed):
    """colour-spine sleeve: spine = a colour of the art, giant vertical logo/title, rating box, barcode, VHS box; front = full-bleed key art with the real logo; optional foot band"""
    import random
    r = random.Random(seed * 67 + 23); logo = ASSETS.get('logo'); hero = ASSETS.get('hero'); mood = mood_of(m); fsub, fbig = MOOD_FONTS[mood]
    SC = _po(st.accent, spine_colour(art, pal, _po(st.spine_hue, r.choice(['deep', 'soft'])) == 'soft')); light = lum(SC) > .22; TX = (20, 18, 18) if light else (248, 244, 234); band = r.random() < .4; barcode_ = r.random() < .6; FX0 = CN.GEO.face_x0; FW = W - FX0
    ink = Image.new('RGB', (W, H), SC); d = ImageDraw.Draw(ink)
    g = (n.hf(7, 1.2)[..., None] - .5) * 20; ink = Image.fromarray(np.clip(np.asarray(ink, np.float32) + g, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(ink)
    fh = H - (70 if band else 0); A, use_lg, lg = front_art(art, hero, logo, m, st, n, seed, FW, fh, fbig)
    paste_arr(ink, A, FX0, 0)
    if use_lg and lg is not None: overlay_logo(ink, A, FX0, 0, lg, st.logo_mode or 'auto', SC, FW, None)
    d = ImageDraw.Draw(ink); d.rectangle([119, 0, 122, H], fill=tuple(int(c * .55) for c in SC)); d.line([FX0, 0, FX0, H], fill=tuple(min(255, int(c * 1.25)) for c in SC), width=1)
    if band:
        d.rectangle([FX0, fh, W, H], fill=SC); d.line([FX0, fh, W, fh], fill=TX, width=2); pass
    # ---- spine stack: publisher chip, giant title, rating / barcode, VHS box
    stud = (m.publisher or m.dev).upper(); fz, stud = fit_name('semi', stud, 80, 16, 9, 1); cx = 60
    put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([14 * k, 16 * k, 106 * k, 62 * k], 7 * k, outline=TX + (255,), width=int(2.2 * k)))); d = ImageDraw.Draw(ink); spaced(d, (cx, 40), ell(stud, fz, 82, 1), fz, TX, 1, 'm')
    top_y, bot_y = 84, (690 if m.rating or barcode_ else 760)
    if logo is not None:
        sl, rot = LG.fit_spine(logo, bot_y - top_y, min(92, CN.GEO.spine_label_w)); sl = LG.spine_ready(sl, LG.rgb_luminance(SC), TX, st.logo_mode, TX, tail=None)   # gamma-coded domain matches logo_stats; omit the small-text tail for an emblematic logo so metallic highlights are not lifted all the way to white
        stamp(ink, sl.convert('RGB'), (cx - sl.width / 2, (top_y + bot_y) / 2 - sl.height / 2), 'spine logo', sl.split()[3], panel='spine')
    else: vspine_text(ink, m.title, fbig, 90, 28, TX, cx, (top_y + bot_y) / 2, bot_y - top_y - 10)
    d = ImageDraw.Draw(ink); y = bot_y + 14
    if m.rating and PRINT.once('rating'): rb = rating_box(m.rating, 48); stamp(ink, rb.convert('RGB'), (cx - rb.width // 2, y), 'rating box', rb.split()[3], panel='spine'); y += rb.height + 10
    if barcode_ and y < 790: barcode(d, cx - 36, y + 2, 72, 28, TX, zlib.crc32(m.title.encode())); spaced(d, (cx, y + 40), 'COMPACT DISC' if band else catno(m), font('med', 10), TX, 1, 'm'); y += 52
    LAYOUT['vhs_rect'] = (cx - 40, 800, cx + 40, 852); put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([(cx - 40) * k, 800 * k, (cx + 40) * k, 852 * k], 7 * k, outline=TX + (255,), width=int(2.4 * k)))); d = ImageDraw.Draw(ink); d.text((cx, 826), 'VHS', font=font('bebas', 36), fill=TX, anchor='mm'); spaced(d, (cx, 868), 'HI-FI STEREO', font('semi', 11), TX, 1, 'm')
    if band:                                                                                           # the foot band's credit line + rating are printed AFTER the spine stack: the spine owns the studio chip / rating, the band gets what is left
        ct, fc = credit(m, 300, 14, 9, 2); spaced(d, (FX0 + 16, fh + 35), ell(ct, fc, 300, 2), fc, TX, 2)
        if m.rating and PRINT.once('rating'): rb = rating_box(m.rating, 44); stamp(ink, rb.convert('RGB'), (W - 16 - rb.width, fh + 10), 'rating box', rb.split()[3])
    LAYOUT['no_ribbon'] = True; LAYOUT['box'] = (FX0 + 12, 12, W - 12, fh - 12); return ink
