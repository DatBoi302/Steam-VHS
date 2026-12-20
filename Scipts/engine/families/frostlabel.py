"""Family "frostlabel": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import random
import numpy as np
from PIL import Image, ImageFilter
import extend_lab as XL
import constraints as CN
from engine.state import ASSETS, FOCUS, LAYOUT
from engine.base import ImageDraw, W, H, FOCUS_ON
from engine.draw import font, lum, spaced, fit_font
from engine.focus import prot_win, PRINT, stamp
from engine.art_look import window_gmask, ink_treat
from engine.spine import glyph_mark
from engine.parts import (
    catno, credit, tagline, wrap2, barcode, wide_art, is_wide, fit_extend_raw, frosted_spine, vhs_code, vspine_text, MOOD_FONTS, mood_of, studio_mark,
    paper_ground, vhs_stack, stamp_stack)

def build_frostlabel(art, m, st, pal, plan, n, seed):
    """roadmap V2, the second blurred-bleed-spine family: the picture runs across the whole sleeve and the spine is a frosted-glass blur of its own left edge (like `wrap`), but the print is a RENTAL-SHELF one: a cream paper label is stuck down the frosted spine (ruled, studio at the head, vertical title, VHS mark at the foot, a colour tick from the art) and a cream title plate with a double rule closes the foot of the face. The plate carries the typeset title only when the capsule has no baked one"""
    if is_wide(art): art = Image.fromarray((np.clip(wide_art(art, W, H, n, seed), 0, 1) * 255).astype(np.uint8))
    r = random.Random(seed * 97 + 13); SPW = CN.GEO.spine_w; fsub, fbig = MOOD_FONTS[mood_of(m)]
    has_baked = bool(FOCUS.get('title')); ph = r.choice([86, 96, 108]) if has_baked else r.choice([150, 170, 190])                  # the capsule already shows its title: the plate shrinks to a credit strip
    front = fit_extend_raw(art, W - SPW, H, seed); left = XL.extend_side(front, SPW, seed + 5, 'left', 'auto'); full = ink_treat(np.concatenate([left, front], 1), n, gm=window_gmask(W - SPW, H), gm_pad=SPW)
    spine = frosted_spine(full[:, :SPW], 4, target=st.spine_tone, chroma=.6); full = full.copy(); full[:, :SPW] = spine * .86
    ink = Image.fromarray((np.clip(full, 0, 1) * 255).astype(np.uint8)); d = ImageDraw.Draw(ink); FX0 = CN.GEO.face_x0; FW = W - FX0
    if FOCUS_ON:                                                                                                          # a baked title / face in the foot: the plate may not cover it - it shrinks to what is left below it, or goes
        tb_ = [(b[1], b[3]) for b, _w, kd in prot_win(W - SPW, H) if b[3] > H - ph - 4 and b[1] > H * .45]
        if tb_: ph = max(0, min(ph, H - int(max(t[1] for t in tb_)) - 10))
        if ph < 56: ph = 0
    d.line([SPW - 1, 0, SPW - 1, H], fill=(14, 12, 10), width=2); d.line([SPW + 1, 0, SPW + 1, H], fill=(236, 230, 214), width=1)
    PAP = r.choice([(240, 234, 216), (246, 242, 230), (232, 224, 200)]); DK = (30, 26, 24); ac = pal['accent'] if lum(pal['accent']) < .6 else (170, 40, 40)
    # ---- spine label
    lx0, lx1, ly0, ly1 = 21, SPW - 21, 34, H - 44; paper = np.asarray(paper_ground(n, PAP, .05), np.uint8)[ly0:ly1, lx0:lx1]; msk = Image.new('L', (lx1 - lx0, ly1 - ly0), 0); ImageDraw.Draw(msk).rounded_rectangle([0, 0, lx1 - lx0 - 1, ly1 - ly0 - 1], 6, fill=255)
    sh_ = Image.new('L', (lx1 - lx0 + 14, ly1 - ly0 + 14), 0); sh_.paste(msk, (7, 7)); sh_ = sh_.filter(ImageFilter.GaussianBlur(3)).point(lambda v_: int(v_ * .5)); ink.paste(Image.new('RGB', sh_.size, (6, 6, 8)), (lx0 - 5, ly0 - 3), sh_)
    ink.paste(Image.fromarray(paper), (lx0, ly0), msk); d = ImageDraw.Draw(ink)
    for yy_ in range(ly0 + 108, ly1 - 120, 26): d.line([lx0 + 8, yy_, lx1 - 8, yy_], fill=tuple(int(c * .82) for c in PAP), width=1)
    d.rectangle([lx0 + 8, ly0 + 90, lx1 - 8, ly0 + 94], fill=ac)                                                                       # the colour tick under the head
    if PRINT.once('studio'): sm_ = studio_mark(m, DK, 58, 34, .9); stamp(ink, sm_.convert('RGB'), (int((lx0 + lx1) / 2 - sm_.width / 2), ly0 + 22), 'studio mark', sm_.split()[3], panel='spine')
    marks_ = vhs_stack(seed, DK, .86); hs_ = sum(g_.height + 12 for g_ in marks_) - 12
    if (ly1 - 72 - hs_ - 10) - (ly0 + 108) < 260: marks_ = [glyph_mark('vhs_box', DK, w=52)] if glyph_mark('vhs_box', DK, w=52) is not None else marks_[-1:]; hs_ = sum(g_.height + 12 for g_ in marks_) - 12
    top_y, bot_y = ly0 + 108, ly1 - 72 - hs_ - 10
    if ASSETS.get('logo') is not None and ASSETS.get('_lt'): vspine_text(ink, m.title.upper(), 'bebas', 62, 24, DK, 59, (top_y + bot_y) / 2, bot_y - top_y - 6, 1, label_w=(lx1 - lx0) - 8)   # 2026-12-16 (census): the paper label is 77px wide; a 91px spine logo spilled off it -- keep the logo on the paper
    else: vspine_text(ink, m.title.upper(), fbig if fbig in ('bebas', 'osw', 'mont9') else 'bebas', 58, 22, DK, 59, (top_y + bot_y) / 2, bot_y - top_y - 6, 1, label_w=(lx1 - lx0) - 8)
    stamp_stack(ink, marks_, (lx0 + lx1) / 2, ly1 - 72)
    d = ImageDraw.Draw(ink); spaced(d, ((lx0 + lx1) / 2, ly1 - 30), str(m.year), font('bebas', 24), DK, 2, 'm'); spaced(d, ((lx0 + lx1) / 2, ly1 - 56), catno(m)[:9], font('med', 12), tuple(int(c * .5) for c in DK), 1, 'm')
    # ---- face plate
    py0 = H - ph; blk = np.asarray(paper_ground(n, PAP, .05), np.uint8)[py0:H, FX0:]
    if ph == 0: LAYOUT['box'] = (FX0 + 6, 6, W - 6, H - 6); LAYOUT['frostlabel'] = True; return ink                           # no room for a plate: the spine label alone
    ink.paste(Image.fromarray(blk), (FX0, py0)); d = ImageDraw.Draw(ink); d.line([FX0, py0, W, py0], fill=DK, width=4); d.line([FX0, py0 + 9, W, py0 + 9], fill=DK, width=1)
    sh2 = np.asarray(ink.crop((FX0, py0 - 14, W, py0)), np.float32) * .82; ink.paste(Image.fromarray(sh2.astype(np.uint8)), (FX0, py0 - 14))
    cx = FX0 + FW / 2
    if not has_baked:
        key = 'bebas' if fbig in ('bebas', 'osw', 'mont9') or r.random() < .55 else fbig; ls_, f_ = wrap2(m.title.upper(), key, FW - 60, 86, 34, 2); lh = int(f_.size * .96); ty = py0 + 30 + (ph - 100 - lh * len(ls_)) / 2
        for i, l in enumerate(ls_): fl, _ = fit_font(key, l, FW - 60, 90, 30, 2); spaced(d, (cx, ty + lh * i + lh / 2), l, fl, DK, 2, 'm')
    s2, f2 = tagline(m, FW - 60, 25, 15) if m.tags else ('', None)
    if s2 and not has_baked: spaced(d, (cx, H - 64), s2, f2, ac, 3, 'm')
    fill_ = has_baked and ph >= 76; compact_ = ph < 120                                                                          # a plate with only a credit line is bare paper: a light spec strip gives it a purpose (the owner 2026-11-05)
    ct, fc = credit(m, FW - 60, 17, 12, 3); spaced(d, (cx, H - (16 if (fill_ and compact_) else 30 if (not has_baked or fill_) else ph // 2 + 4)), ct, fc, tuple(int(c * .45) for c in DK), 3, 'm')
    if fill_:
        rf = random.Random(seed * 29 + 5); x0f, x1f = FX0 + 30, W - 30; y0f = py0 + (16 if compact_ else 26); y1f = H - (32 if compact_ else 56); lab = tuple(int(c * .5) for c in DK); fL = font('med', 14 if compact_ else 15); fV = font('bebas', 28); code = vhs_code(m); gen = (m.tags[0] if m.tags else 'VIDEO').upper()
        if compact_ or rf.random() < .62:                                                                                  # three ruled spec cells: label over value
            cells_ = [('RUNNING TIME', code.split('-')[1] + ' MIN'), ('RELEASED', str(m.year)), rf.choice([('SOUND', 'HI-FI STEREO'), ('SOUND', 'NTSC STEREO'), ('FORMAT', 'VHS HQ'), ('GENRE', min([t_.upper() for t_ in m.tags] or ['VIDEO'], key=len)[:14])])]
            cw_ = (x1f - x0f) / 3; yc_ = (y0f + y1f) / 2; ly_, vy_, vh_ = (-10, 11, 25) if compact_ else (-17, 16, 32)
            for i, (lb_, vl_) in enumerate(cells_):
                xc_ = x0f + cw_ * (i + .5); spaced(d, (xc_, yc_ + ly_), lb_, fL, lab, 2, 'm'); fv_, _ = fit_font('bebas', vl_, cw_ - 18, vh_, 14, 1); spaced(d, (xc_, yc_ + vy_), vl_, fv_, DK, 1, 'm')
                if i: d.line([x0f + cw_ * i, yc_ - (20 if compact_ else 26), x0f + cw_ * i, yc_ + (22 if compact_ else 28)], fill=lab, width=1)
            if not compact_: d.line([x0f, yc_ - 40, x1f, yc_ - 40], fill=lab, width=1); d.line([x0f, yc_ + 42, x1f, yc_ + 42], fill=lab, width=1)
        else:                                                                                                  # a barcode + catalogue number on the left, the tag line and year on the right
            bh_ = min(46, y1f - y0f - 24); by_ = (y0f + y1f) / 2 - bh_ / 2 - 6; barcode(d, x0f + 4, int(by_), 118, bh_, DK, seed); spaced(d, (x0f + 63, by_ + bh_ + 14), catno(m)[:11], font('med', 12), lab, 2, 'm')
            d.line([x0f + 150, by_ - 2, x0f + 150, by_ + bh_ + 20], fill=lab, width=1); tg_, ft_ = tagline(m, x1f - x0f - 190, 27, 15) if m.tags else (gen, font('bebas', 25)); spaced(d, ((x0f + 160 + x1f) / 2, by_ + 10), tg_, ft_, ac, 3, 'm'); spaced(d, ((x0f + 160 + x1f) / 2, by_ + bh_ - 6), str(m.year) + '  ·  ' + code, font('bebas', 27), DK, 2, 'm')
    LAYOUT['box'] = (FX0 + 6, 6, W - 6, H - 6); LAYOUT['frostlabel'] = True; PRINT.add('plate', (FX0, py0, W, H), tags=('flush', 'bleed')); LAYOUT.setdefault('rects', []).append(('cutout', (FX0, py0, W, H))); return ink                    # the picture runs under the plate (full panel box = the real fit); the plate is a registered print so stickers keep off it
