"""Family "grindhouse": its builder and the helpers only it uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import numpy as np, cv2
from PIL import Image
from engine.state import LAYOUT
from engine.base import ImageDraw, W, H, AX0, AX1
from engine.draw import font, spaced, swidth, fit_font, ellipsize
from engine.focus import PRINT, reg
from engine.parts import credit, wrap2, corner_pick, fit_extend_raw, vspine_text

def build_grindhouse(art, m, st, pal, plan, n, seed):
    """grindhouse / exploitation xerox: one spot colour + black on cheap stock, the picture reduced to a coarse halftone, a huge slab title block, typewriter tagline, billing block, 'NOW ON VIDEO' burst"""
    rg = np.random.default_rng(seed + 31); import random as _r; r = _r.Random(seed * 41 + 7)
    GR = r.choice([((226, 208, 160), (176, 36, 30)), ((236, 206, 52), (184, 30, 34)), ((196, 40, 34), (240, 226, 190)), ((222, 214, 190), (30, 60, 150))]); PAPER, SPOT = GR; K = (22, 20, 22)
    ink = Image.new('RGB', (W, H), PAPER); d = ImageDraw.Draw(ink)
    ah = 636; A = fit_extend_raw(art, AX1 - AX0, ah, seed); A = A if A.shape[0] <= ah else A[:ah]; h_, w_ = A.shape[:2]
    g = (A * np.array([.30, .59, .11], np.float32)).sum(2); g0_ = g.copy()
    rgx = _r.Random(seed * 17 + 5); gfx = st.grind_fx if st.grind_fx in ('faint', 'light', 'standard', 'heavy') else rgx.choices(['standard', 'light', 'faint', 'heavy'], [.66, .14, .08, .12])[0]                   # round 12 (owner): the screen's strength is a variable: standard about two covers in three, two lighter levels and one harder
    GA_, GP_, GC_, GG_ = {'standard': (1., 1., 1.45, 260), 'light': (.62, 1., 1.3, 200), 'faint': (.34, 1., 1.2, 140), 'heavy': (1., 1.3, 1.9, 560)}[gfx]; LAYOUT['grind_fx'] = gfx; g = np.clip((g0_ - g0_.mean()) * GC_ + .52, 0, 1)
    ang = np.deg2rad(r.choice([45, 22, 67])); per = r.choice([5., 6., 7.]) * GP_; y_, x_ = np.mgrid[0:h_, 0:w_].astype(np.float32); u = x_ * np.cos(ang) + y_ * np.sin(ang); v_ = -x_ * np.sin(ang) + y_ * np.cos(ang)
    scr = .5 + .5 * np.sin(2 * np.pi * u / per) * np.sin(2 * np.pi * v_ / per); cover = (1 - g); dots = (cover > scr * .92 + .04) | (g < .16)
    tone = np.where(dots[..., None], np.array(K, np.float32), np.array(PAPER, np.float32)); spot = (cover > .38) & (cover < .62) & (~dots) & (rg.random((h_, w_)) < .5)
    tone = np.where(spot[..., None], np.array(SPOT, np.float32), tone)
    if GA_ < 1.:                                                                                                  # a lighter screen: the picture's own colours, printed on the stock, show through the dots
        und_ = np.clip(A * 255 * (np.array(PAPER, np.float32) / 255.) * 1.08 + 8, 0, 255); tone = tone * GA_ + und_ * (1 - GA_)
    tone = cv2.GaussianBlur(tone, (0, 0), .55); T = Image.fromarray(np.clip(tone, 0, 255).astype(np.uint8))
    ink.paste(T, (AX0, 0)); d.rectangle([AX0, 0, AX1, ah], outline=K, width=3)
    # photocopier grit: speckles + a few long scratches over the picture
    for _ in range(GG_): x, y, rr = int(rg.integers(AX0, AX1)), int(rg.integers(0, ah)), int(rg.integers(1, 3)); d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=K)
    for _ in range(3): x = int(rg.integers(AX0 + 20, AX1 - 20)); y0_ = int(rg.integers(0, ah - 160)); d.line([x, y0_, x + int(rg.integers(-6, 6)), y0_ + int(rg.integers(60, 160))], fill=PAPER, width=1)
    # title block: black slab, paper-coloured condensed title with a spot-colour offset shadow
    by0, by1 = ah + 10, ah + 150; d.rectangle([AX0, by0, AX1, by1], fill=K)
    ls, f = wrap2(m.title.upper(), 'bebas', 440, 118, 44, 3); lh = int(f.size * .92); ty = (by0 + by1) / 2 - (len(ls) - 1) * lh / 2
    for i, l in enumerate(ls):
        d.text((360 + 4, ty + i * lh + 4), l, font=f, fill=SPOT, anchor='mm'); d.text((360, ty + i * lh), l, font=f, fill=PAPER, anchor='mm')
    ft = font('type', 17); tg = [t.upper() for t in m.tags if t] or ['VHS']; tl = next(('  *  '.join(tg[:k]) for k in range(len(tg), 0, -1) if swidth('  *  '.join(tg[:k]), ft, 2) <= 420), ellipsize(tg[0], ft, 420, 2)); spaced(d, (360, by1 + 24), tl, ft, K, 2, 'm')
    cr, fc = credit(m, 440, 13, 10, 2); spaced(d, (360, by1 + 52), cr, fc, K, 2, 'm'); d.line([AX0 + 4, by1 + 70, AX1 - 4, by1 + 70], fill=K, width=2)
    fr_ = font('semi', 15); rl_ = f'{m.year}    *    NTSC STEREO' if ('rating' in st.labels and m.rating) or not m.rating else f'RATED {m.rating}    *    {m.year}    *    NTSC STEREO'[:70]     # the rating box already says it: the billing line must not run under the box's corner slot
    spaced(d, (max(360, 215 + swidth(rl_, fr_, 3) / 2) if 'rating' in st.labels and m.rating else 360, 884), rl_, fr_, K, 3, 'm')
    # 'NOW ON VIDEO' burst, tipped, over the picture's corner: the family's look of the 'burst' label (optional, one badge per cover, keeps off faces / baked titles / other stickers)
    if 'burst' in st.labels and PRINT.once('badge'):
        c1_, c2_ = ((AX1 - 90, 90), (AX0 + 90, 94)) if r.random() < .6 else ((AX0 + 90, 94), (AX1 - 90, 90)); cx_, cy_ = corner_pick([c1_, c2_, (AX0 + 90, ah - 84), (AX1 - 90, ah - 84)], (132, 132), AX0, 0, AX1 - AX0, ah); pts = []        # 90 px in: the 132 px burst keeps the sleeve's safe margin
        for i in range(28): a_ = i * np.pi / 14; rr = 66 if i % 2 == 0 else 50; pts.append((cx_ + rr * np.cos(a_), cy_ + rr * np.sin(a_)))
        d.polygon(pts, fill=SPOT, outline=K); bw_ = m.badge.upper() if m.badge and m.badge != '1 PLAYER' else ''; l1_, l2_ = ('NOW ON', 'VIDEO!') if not bw_ else ((bw_.split(' ', 1) + [''])[0], (bw_.split(' ', 1) + [''])[1])
        bt = Image.new('RGBA', (130, 70), (0, 0, 0, 0)); bd = ImageDraw.Draw(bt); fb = fit_font('bebas', l1_, 100, 27, 14, 0)[0]; bd.text((65, 20 if l2_ else 35), l1_, font=fb, fill=K + (255,), anchor='mm')
        if l2_: bd.text((65, 48), l2_, font=fit_font('bebas', l2_, 100, 34, 14, 0)[0], fill=K + (255,), anchor='mm')
        bt = bt.rotate(r.choice([-12, 10]), expand=True, resample=Image.BICUBIC); ink.paste(bt, (int(cx_ - bt.width / 2), int(cy_ - bt.height / 2)), bt); reg('burst', (cx_ - 66, cy_ - 66, cx_ + 66, cy_ + 66))
    # spine: spot-colour slab, black type, hatching
    d.rectangle([0, 0, 119, H], fill=SPOT); d.rectangle([116, 0, 119, H], fill=K)
    for y in range(0, H, 14): d.line([0, y + 10, 18, y], fill=K, width=1); d.line([96, y + 10, 112, y], fill=K, width=1)
    LAYOUT['vhs_rect'] = (22, 28, 92, 84); d.rectangle([22, 28, 92, 84], fill=K); spaced(d, (57, 56), 'VHS', font('bebas', 40), PAPER, 2, 'm')
    vspine_text(ink, m.title.upper(), 'bebas', 92, 36, K, 58, 460, 600, 3); d.rectangle([22, 836, 92, 876], outline=K, width=3); spaced(d, (57, 856), str(m.year), font('semi', 20), K, 2, 'm')
    LAYOUT['box'] = (AX0, 0, AX1, ah); return ink
