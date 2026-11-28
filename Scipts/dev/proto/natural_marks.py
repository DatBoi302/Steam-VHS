"""Prototype (runtime patch only): face marks that read as designed + hand-applied instead of a 12-point grid.
 1. printed glyphs (format logos) first try the spot NEXT TO a mark already printed on that edge (same baseline, 10 px gap):
    rows of marks like a real sleeve's format strip, instead of one mark per corner;
 2. stuck-on stickers are hand-applied: tilted a few degrees, set in from the corner by a seeded random amount (not the shared margin)."""
import random, zlib
import engine.labels as LB
from engine.state import LAYOUT
GLYPHS = {'vhsbox', 'hifi', 'ntsc', 'gridbadge', 'globe', 'tile', 'diamond'}
ROW = ('rating box', 'emblem', 'score stamp', 'studio mark')
NB = ['n0', 'n1', 'n2', 'n3']; GAP = 14                    # > place_extras' 12 px crowding ring

def apply():
    for k in GLYPHS:
        LB.EXTRA_PREF[k] = NB + [p for p in LB.EXTRA_PREF[k] if p not in NB]
    orig = LB._corners
    def corners(w, h):
        cs = orig(w, h); x0, y0, x1, y1 = LAYOUT.get('_cbox') or LAYOUT['box']
        ix0, ix1, iy0, iy1 = max(x0 + 10, LB.FRONT0 + LB.MARGIN), min(x1 - 10, LB.W - LB.MARGIN), max(y0 + 10, LB.MARGIN), min(y1 - 10, LB.H - LB.MARGIN)
        rects = [r for n, r in LAYOUT.get('rects', []) if n in ROW or (n.startswith('extra ') and n[6:] in GLYPHS)]
        nb = []
        for r in rects:
            y = (r[1] + r[3]) / 2 - h / 2; y = min(max(y, iy0), iy1 - h)                  # centred on the row's middle line (a short mark bottom-aligned with tall ones looked dropped)
            nb += [(r[2] + GAP, y), (r[0] - GAP - w, y)]
        nb = [p for p in nb if ix0 <= p[0] and p[0] + w <= ix1 and iy0 <= p[1] and p[1] + h <= iy1]
        block = (rects[0][0], rects[0][1]) if rects else (ix0, iy0)                   # a spot that fails (sits on an existing mark) when there is no neighbour
        for i, n in enumerate(NB): cs[n] = nb[i] if i < len(nb) else (block if rects else (-10 ** 4, -10 ** 4))
        if LAYOUT.get('phys'):                                                        # hand-applied: each corner set in by its own seeded amount
            rr = random.Random(zlib.crc32(f'{w}x{h}x{len(LAYOUT.get("rects", []))}'.encode()))
            for n, (x, y) in list(cs.items()):
                if n in NB: continue
                dx = rr.uniform(4, 26) * (1 if x < (ix0 + ix1 - w) / 2 else -1 if x > (ix0 + ix1 - w) / 2 + 1 else rr.choice((-1, 1)) * .5)
                dy = rr.uniform(4, 22) * (1 if y < (iy0 + iy1 - h) / 2 else -1)
                cs[n] = (x + dx, y + dy)
        return cs
    LB._corners = corners
    orig_sb = LB._slot_box
    def slot_box(w, h, prefs, drop_at=.2, kind='sticker'):
        prefs = [p for p in prefs if not (isinstance(p, str) and p in NB and LB._corners(w, h)[p][0] < -1000)]
        return orig_sb(w, h, prefs, drop_at, kind) if prefs else None
    LB._slot_box = slot_box
    import stickers as SK
    from PIL import Image
    for fn in ('price_sticker', 'barcode_sticker', 'gold_seal', 'hologram_sticker', 'rewind_strip', 'new_lower_price'):
        f0 = getattr(SK, fn)
        def tilted(*a, _f=f0, _n=fn, **k):
            im = _f(*a, **k); s = k.get('seed', 0) or 0
            ang = random.Random(zlib.crc32(f'{_n}{s}'.encode())).choice((-1, 1)) * random.Random(s * 7 + 3).uniform(2.5, 7.)
            return im.convert('RGBA').rotate(ang, expand=True, resample=Image.BICUBIC)
        setattr(SK, fn, tilted)
