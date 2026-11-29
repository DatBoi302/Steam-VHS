"""Family "collector": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import numpy as np, cv2
from PIL import Image, ImageFilter
import logo_engine as LG
import constraints as CN
from engine.state import ASSETS, FOCUS, LAYOUT
from engine.base import ImageDraw, W, H
from engine.draw import font, lum, spaced, swidth
from engine.focus import _po, note, title_free, _ov, title_clip_risk, prot_win, PRINT, stamp
from engine.art_look import ink_treat
from engine.parts import (
    put_logo, crop_window, wrap2, wide_art, is_wide, fit_extend, ss_layer, put, paste_arr, frosted_spine, vspine_text, darken_rows, darken_rows_to, MOOD_FONTS, mood_of,
    studio_mark, hero_window, title_logo, grade_hero, soft_spine_colour, make_emblem)

def rounded_thumb(img, w, h, rad=6):
    t = img.convert('RGB').resize((w * 3, h * 3), Image.LANCZOS); mk = Image.new('L', t.size, 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, t.width - 1, t.height - 1], rad * 3, fill=255)
    t = t.convert('RGBA'); t.putalpha(mk); return t.resize((w, h), Image.LANCZOS)

def chip_text_fit(txt, fkey, max_w, hi, lo):
    ls, f = wrap2(txt.upper(), fkey, max_w, hi, lo, 1); return ls[:2], f

def flat_spine_panel(col, n):
    P = np.zeros((H, 119, 3), np.float32) + np.array(col, np.float32) / 255; xs = np.linspace(0, 1, 119)[None, :, None]; P = P * (.95 + .08 * np.sin(xs * np.pi) - .03 * xs)
    return np.clip(P + (n.hf(95, .8)[:, :119, None] - .5) * .045 + (n.lf(70, 96)[:, :119, None] - .5) * .05, 0, 1)

def art_spine_panel(Aedge, n, target=.28, Aglobal=None):
    """a spine panel (H x SPW) in the colour of the art's own left edge: hue kept, saturation lifted (real sleeves use a clean, vivid spine colour), brightness set to a mid-dark tone
    for cream type, smoothed top->bottom, grain + cylindrical sheen"""
    edge = Aedge.mean(1).astype(np.float32); sm = cv2.GaussianBlur(edge[None], (0, 0), sigmaX=70, sigmaY=.1).astype(np.float32)
    if Aglobal is not None: sm = sm * .5 + Aglobal.reshape(-1, 3).mean(0)[None, None, :] * .5          # half the picture's overall colour: steadier hue than a single edge column
    hsv = cv2.cvtColor(np.clip(sm, 0, 1).astype(np.float32), cv2.COLOR_RGB2HSV); hsv[..., 1] = np.clip(hsv[..., 1] * 1.45 + .10, .30, .88)
    rgb = cv2.cvtColor(hsv.astype(np.float32), cv2.COLOR_HSV2RGB)[0]; l2 = (rgb * [.2126, .7152, .0722]).sum(1, keepdims=True); rgb = rgb * np.clip(target / np.maximum(l2, .03), .25, 2.2)
    P = np.repeat(np.clip(rgb, 0, 1)[:, None, :], 119, 1); xs = np.linspace(0, 1, 119)[None, :, None]; P = P * (.94 + .10 * np.sin(xs * np.pi) - .04 * xs)
    return np.clip(P + (n.hf(95, .8)[:, :119, None] - .5) * .05, 0, 1)

def lockup_extras(ink, cx, cy, lgw, lgh, m, variant, col, place, fsub):
    """small print around the logo: tagline with rules, studio line, or a plate"""
    d = ImageDraw.Draw(ink); sl = (m.slogan or '').upper(); f = font(fsub if fsub in ('semi', 'med', 'bebas') else 'semi', 17); _sp = globals()['spaced']
    def sp_(dd, xy, text, ff, fill, sp=0, anchor='l'):
        _sp(dd, (xy[0] + 1, xy[1] + 2), text, ff, (0, 0, 0), sp, anchor); _sp(dd, (xy[0] + 2, xy[1] + 3), text, ff, (0, 0, 0), sp, anchor); _sp(dd, xy, text, ff, fill, sp, anchor)
    yy_ = cy + lgh / 2 + 24 if place == 'top' else cy - lgh / 2 - 24
    if variant == 'tagline' and sl:
        tw = swidth(sl, f, 4); sp_(d, (cx, yy_), sl, f, col, 4, 'm'); d.line([cx - tw / 2 - 56, yy_, cx - tw / 2 - 14, yy_], fill=col, width=1); d.line([cx + tw / 2 + 14, yy_, cx + tw / 2 + 56, yy_], fill=col, width=1)
    elif variant == 'studio':
        dv = (m.dev or '').upper(); t = '' if not dv else (dv + ' PRESENTS' if dv.startswith('THE ') else ('AN ' if dv[:1] in 'AEIOU' else 'A ') + dv + ' GAME')      # LT58: 'A EXPLOSIVE SQUAT GAMES GAME'; f2 = font('med', 14); sp_(d, (cx, yy_), t, f2, col, 5, 'm')
    elif variant == 'plate':
        y0_, y1_ = cy - lgh / 2 - 26, cy + lgh / 2 + 26; d.line([FX_PLATE, y0_, W - 10, y0_], fill=col, width=1); d.line([FX_PLATE, y1_, W - 10, y1_], fill=col, width=1)

FX_PLATE = 140

def face_cover_place(lw, lh, FW, H, y_top, y_foot, pad=18):
    """'top' / 'foot' = the end of a FW x H picture window where a lw x lh logo covers fewer faces (None when no face is covered either way)"""
    pw = prot_win(FW, H) if FOCUS else []
    if not any(kd == 'face' for _, _, kd in pw): return None
    bx = lambda y: (FW / 2 - lw / 2 - pad, y - pad, FW / 2 + lw / 2 + pad, y + lh + pad)
    ov = {p: sum(w_ * _ov(bx(y), b_) for b_, w_, kd in pw if kd == 'face') for p, y in (('top', y_top), ('foot', y_foot))}
    return None if ov['top'] == ov['foot'] else min(ov, key=ov.get)

def build_collector(art, m, st, pal, plan, n, seed):
    """black collector spine (emblem / vertical logo / framed thumbnail / genre chips / studio / VHS box) + full-bleed key art with the real logo placed on it"""
    import random
    r = random.Random(seed * 41 + 9); logo = ASSETS.get('logo'); hero = ASSETS.get('hero'); mood = mood_of(m); fsub, fbig = MOOD_FONTS[mood]
    gold = (214, 176, 92); d0_ = gold if r.random() < .55 else pal['accent']; d1_ = r.choice(['gold', 'gold', 'double', 'rounded', 'ornate', 'none']); chips_n = r.choice([1, 2, 2]); d2_ = r.choice(['black', 'art', 'art', 'glass']); d3_ = r.choice(['deep', 'soft', 'sky']); d4_ = r.choice(['natural', 'film', 'film', 'dusk', 'matte', 'vivid']); d5_ = r.choice(['plain', 'plain', 'tagline', 'studio', 'plate'])      # v3: every draw is made whether or not the option is pinned, so pinning one option leaves the seed's other choices where they were
    ACC = st.accent or d0_; CR = (240, 232, 212); frame = st.frame_style or d1_; spine_style = st.spine_style or ('art' if st.spine_hue else d2_); spine_hue = st.spine_hue or d3_; grade = st.grade or d4_; lockup = st.lockup or d5_                 # (a chosen spine colour implies the artwork-coloured spine: no hidden second switch)
    place = r.choices(['top', 'foot', 'center'], [.47, .53, 0])[0]; lmode = st.logo_mode or 'auto'; FX0 = CN.GEO.face_x0; FW = W - FX0; SPW = CN.GEO.spine_w
    ink = Image.new('RGB', (W, H), (9, 9, 11)); d = ImageDraw.Draw(ink)
    # ---- front (v3, ONE pipeline): the picture is the capsule unless the user chose the hero (render() only passes a hero then); the real logo, the grade and the print around the logo work on either.
    #      The logo is printed whenever the picture shows no title of its own (a hero, a capsule without a baked title, or one whose title was painted out)
    HA = hero_window(hero, FW, H, seed) if hero is not None else None
    use_logo_front = bool(logo is not None and (hero is not None or title_free(art)))
    if logo is not None and not use_logo_front: note('front logo', 'logo', 'the title in the picture', 'the capsule shows its own title and it could not be painted out cleanly')
    if hero is not None: A = ink_treat(HA, n); LAYOUT['hero_used'] = True
    elif is_wide(art): A = wide_art(art, FW, H, n, seed)
    elif title_clip_risk(art, FW, H): A = fit_extend(art, FW, H, n, seed, .3)         # a side crop would slice the baked title: whole art, invented rows instead
    else:                       # capsule art (title baked in): saliency-panned crop (inventing 25% of a poster showed as tiled blocks on flat / pale posters)
        A = ink_treat(np.asarray(crop_window(art, 0, art.height, FW / H).resize((FW, H), Image.LANCZOS), np.float32) / 255, n)
    A = grade_hero(np.asarray(A, np.float32), grade, .18 if grade != 'natural' else .0)
    if hero is not None and logo is None: logo = title_logo(m.title, fbig, FW - 90, 200); use_logo_front = True
    if not use_logo_front and st.lockup not in (None, 'plain'): note('print around the logo', st.lockup, 'none', 'no logo is printed on this cover')
    if use_logo_front and place != 'center':      # put the logo where the picture is quietest (top or foot band), not over the subject
        gq = cv2.GaussianBlur(cv2.cvtColor((np.clip(A, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 1.5); en_ = np.abs(cv2.Sobel(gq, cv2.CV_32F, 1, 0)) + np.abs(cv2.Sobel(gq, cv2.CV_32F, 0, 1))
        et_, ef_ = float(en_[:260].mean()), float(en_[-300:].mean()); place = 'top' if et_ * .85 < ef_ else 'foot'
        lg_ = LG.fit(logo, FW - 84, 230); fo_ = face_cover_place(lg_.width, lg_.height, FW, H, 66, H - 70 - lg_.height)
        if fo_: place = fo_                                                                                    # eyes first: the logo goes where it covers fewer faces
    if use_logo_front:
        lw_, lh_ = (FW - 84, 230) if place != 'center' else (FW - 110, 300); lg = LG.fit(logo, lw_, lh_)
        if place == 'top': A = darken_rows(A, 0, int(lg.height + 190), .52, 1.)[:, :, :]; cy_ = 66 + lg.height / 2
        elif place == 'foot': A = darken_rows_to(A, H - int(lg.height + 230), H, .42); cy_ = H - 70 - lg.height / 2
        else: cy_ = H * .5
    paste_arr(ink, A, FX0, 0)
    if use_logo_front:
        cx_ = FX0 + FW / 2; bgl = LG.bg_luminance(ink, (int(cx_ - lg.width / 2), int(cy_ - lg.height / 2), int(cx_ + lg.width / 2), int(cy_ + lg.height / 2)))
        lg0 = lg; lg = LG.prepare(lg, bgl, lmode, ACC); weak = lg is lg0 and not LG.legible(lg0, bgl)
        if weak:                      # a coloured logo that does not contrast with the art: darken / lighten the art behind it so it keeps its own colours
            sh = Image.new('L', (W, H), 0); sh.paste(lg.split()[3].filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(14)), (int(cx_ - lg.width / 2), int(cy_ - lg.height / 2)))
            ink.paste(Image.new('RGB', (W, H), (8, 8, 10) if LG.logo_stats(lg0)['lum'] >= bgl else (245, 240, 228)), (0, 0), sh.point(lambda v_: int(v_ * .5)))
        if lockup == 'plate':
            pl = Image.new('RGBA', (FW - 24, int(lg.height + 52)), (6, 6, 8, 150)); ink.paste(Image.new('RGB', pl.size, (6, 6, 8)), (FX0 + 12, int(cy_ - pl.height / 2)), pl.split()[3])
        put_logo(ink, lg, cx_, cy_, shadow=.6, blur=5, off=(2, 4), outline=0)
        FX_PL = FX0 + 14; globals()['FX_PLATE'] = FX_PL; lockup_extras(ink, cx_, cy_, lg.width, lg.height, m, lockup, ACC, place, fsub)
    d = ImageDraw.Draw(ink)
    # ---- frame lines on the picture
    def fr(dd, k):
        x0, y0, x1, y1 = FX0 + 14, 14, W - 14, H - 14
        if frame in ('gold', 'double'): dd.rectangle([x0 * k, y0 * k, x1 * k, y1 * k], outline=ACC + (230,), width=int(2 * k))
        if frame == 'double': dd.rectangle([(x0 + 7) * k, (y0 + 7) * k, (x1 - 7) * k, (y1 - 7) * k], outline=ACC + (170,), width=int(1 * k))
        if frame == 'rounded': dd.rounded_rectangle([x0 * k, y0 * k, x1 * k, y1 * k], 30 * k, outline=ACC + (230,), width=int(2.4 * k))
        if frame == 'ornate':                  # ornate game-box frame: double rule, corner brackets and diamonds, diamonds at the mid-points
            dd.rectangle([x0 * k, y0 * k, x1 * k, y1 * k], outline=ACC + (235,), width=int(2.2 * k)); dd.rectangle([(x0 + 6) * k, (y0 + 6) * k, (x1 - 6) * k, (y1 - 6) * k], outline=ACC + (190,), width=int(1 * k))
            for (cx_, cy_, sx_, sy_) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
                dd.line([(cx_ + sx_ * 3) * k, (cy_ + sy_ * 26) * k, (cx_ + sx_ * 3) * k, (cy_ + sy_ * 3) * k, (cx_ + sx_ * 26) * k, (cy_ + sy_ * 3) * k], fill=ACC + (235,), width=int(3 * k))
                dd.polygon([((cx_ + sx_ * 14) * k, (cy_ + sy_ * 14) * k), ((cx_ + sx_ * 20) * k, (cy_ + sy_ * 20) * k), ((cx_ + sx_ * 14) * k, (cy_ + sy_ * 26) * k), ((cx_ + sx_ * 8) * k, (cy_ + sy_ * 20) * k)], fill=ACC + (235,))
            for (mx_, my_) in (((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1), (x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2)):
                dd.polygon([((mx_ - 7) * k, my_ * k), (mx_ * k, (my_ - 7) * k), ((mx_ + 7) * k, my_ * k), (mx_ * k, (my_ + 7) * k)], fill=ACC + (235,))
    if frame != 'none': put(ink, ss_layer(fr)); d = ImageDraw.Draw(ink)
    # ---- spine
    SACC = ACC
    if spine_style == 'art' or spine_style == 'glass':
        if spine_style == 'art' and spine_hue in ('soft', 'sky'):
            ca = np.asarray(art.convert('RGB').resize((96, 144)), np.float32) / 255; P = flat_spine_panel(soft_spine_colour(ca[:56] if spine_hue == 'sky' else ca), n)      # sky = the top band's colour (the lavender-Peak look)       # the capsule is the artwork the user picked: its colours name the spine
        elif spine_style == 'art': P = art_spine_panel(A[:, :36], n, .27, A[::6, ::6])
        else: P = frosted_spine(A[:, :SPW + 30], 12, target=.26)[:, :SPW]
        paste_arr(ink, P, 0, 0); pm = np.array([int(x * 255) for x in P.reshape(-1, 3).mean(0)]); light_sp = lum(tuple(int(c) for c in pm)) > .34
        if light_sp: CR = (28, 22, 30)                                    # dark type on a light spine
        SACC = tuple(int(c) for c in (np.array(CR) * .82 + pm * .18))
        d = ImageDraw.Draw(ink); d.rectangle([SPW, 0, FX0 - 1, H], fill=tuple(int(c * .35) for c in P.reshape(-1, 3).mean(0) * 255))
    else: d.rectangle([0, 0, SPW, H], fill=(10, 9, 9)); d.rectangle([SPW, 0, FX0 - 1, H], fill=(4, 4, 4))
    put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([7 * k, 7 * k, (SPW - 7) * k, (H - 7) * k], 12 * k, outline=SACC + (200,), width=int(1.6 * k)))); d = ImageDraw.Draw(ink)
    cx = SPW // 2 + 1; y = 20
    ring = SACC if lum(SACC) > .12 else CR; em = make_emblem(art, m, st.emblem_src or 'auto', 66); put_xy = (cx - 33, y + 6)
    ink.paste(em.convert('RGB'), put_xy, em.split()[3]); LAYOUT.setdefault('emb', []).append((put_xy[0], put_xy[1], put_xy[0] + em.width, put_xy[1] + em.height)); put(ink, ss_layer(lambda dd, k: dd.ellipse([(cx - 37) * k, (y + 2) * k, (cx + 37) * k, (y + 76) * k], outline=ring + (255,), width=int(2.6 * k)))); d = ImageDraw.Draw(ink); y = 112
    thumb_on = _po(st.spine_thumb, r.random() < .65 and not FOCUS.get('title'))                   # the thumbnail is the art: with a baked title in it the spine would show the title twice
    top_logo, bot_thumb, bot_chip, bot_studio, bot_vhs = y, (560 if thumb_on else 688), 700, 762, 808
    if logo is not None:
        sl, rot = LG.fit_spine(logo, bot_thumb - 12 - top_logo, min(92, CN.GEO.spine_label_w)); sl = LG.spine_ready(sl, .9, CR, None if lmode in ('auto', 'orig') else lmode, SACC) if lum(CR) < .3 else LG.prepare(sl, .05, 'auto' if lmode in ('auto', 'orig') else lmode, SACC)
        sl = sl.convert('RGBA'); stamp(ink, sl.convert('RGB'), (cx - sl.width / 2, (top_logo + bot_thumb - 12) / 2 - sl.height / 2), 'spine logo', sl.split()[3], panel='spine'); LAYOUT.setdefault('logo_used', []).append('spine')       # round 12 (S8, Firewatch): registered like every other spine logo, so the legibility pass on the FINISHED picture can re-tone it (the spine re-ink moved the ground under a logo that was prepared for a dark one)
    else: vspine_text(ink, m.title, fbig, 74, 24, CR, cx, (top_logo + bot_thumb - 12) / 2, bot_thumb - 12 - top_logo - 10)
    d = ImageDraw.Draw(ink)
    if thumb_on: th = rounded_thumb(art, 78, 117, 7); put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([(cx - 44) * k, (bot_thumb - 4) * k, (cx + 44) * k, (bot_thumb + 128) * k], 10 * k, outline=SACC + (255,), width=int(2.2 * k))))                     # round 12 (owner: 'a weird black background behind the capsule on the spine'): no solid black card behind the thumbnail, the spine's own ground shows round it
    if thumb_on: ink.paste(th.convert('RGB'), (cx - 39, bot_thumb + 2), th.split()[3]); LAYOUT.setdefault('emb', []).append((cx - 44, bot_thumb - 4, cx + 44, bot_thumb + 128)); PRINT.add('plate', (cx - 44, bot_thumb - 4, cx + 44, bot_thumb + 128), panel='spine', tags=('flush', 'bleed'))      # round 12: the framed thumbnail is a printed thing, not a 'coloured design band' (its yellow made the whole row band keep the old black ground)
    d = ImageDraw.Draw(ink)
    tags = [t for t in m.tags[:4]]; cy_ = bot_chip; made = 0
    for t in tags:
        if made >= chips_n: break
        ls, f = chip_text_fit(t, fsub, 80, 14, 9)
        if len(ls) > 1 and swidth(max(ls, key=len), f, 1) > 82: continue
        hh = 16 + len(ls) * (f.size + 1)
        if cy_ + hh > bot_studio - 6: break
        put(ink, ss_layer(lambda dd, k, cy_=cy_, hh=hh: dd.rounded_rectangle([(cx - 42) * k, cy_ * k, (cx + 42) * k, (cy_ + hh) * k], 6 * k, outline=SACC + (230,), width=int(1.8 * k)))); d = ImageDraw.Draw(ink)
        for i, l in enumerate(ls): d.text((cx, cy_ + 9 + f.size // 2 + i * (f.size + 1)), l, font=f, fill=SACC if lum(SACC) > .2 else CR, anchor='mm')
        cy_ += hh + 6; made += 1
    if PRINT.once('studio'): sm_ = studio_mark(m, CR, 90, 30, .9 if lum(CR) < .3 else .1, st.studio_style); stamp(ink, sm_.convert('RGB'), (int(cx - sm_.width / 2), int(bot_studio + 2 + (30 - sm_.height) // 2)), 'studio mark', sm_.split()[3], panel='spine')
    put(ink, ss_layer(lambda dd, k: dd.rounded_rectangle([(cx - 38) * k, bot_vhs * k, (cx + 38) * k, (bot_vhs + 44) * k], 6 * k, outline=CR + (255,), width=int(2.2 * k)))); d = ImageDraw.Draw(ink)
    LAYOUT['vhs_rect'] = (cx - 40, bot_vhs + 3, cx + 40, bot_vhs + 68); d.text((cx, bot_vhs + 23), 'VHS', font=font('bebas', 32), fill=CR, anchor='mm'); spaced(d, (cx, bot_vhs + 62), 'HI-FI STEREO', font('semi', 11), CR, 1, 'm')
    if use_logo_front: LAYOUT['logo_band'] = place
    LAYOUT['box'] = (FX0 + 16, 16, W - 16, H - 16 - (240 if place == 'foot' and use_logo_front else 0)); return ink
