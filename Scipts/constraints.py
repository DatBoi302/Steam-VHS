#!/usr/bin/env python3
"""Shared constraint layer of the VHS engine (Docs/guides/CONSTRAINTS-AUDIT.md section 4): ONE geometry source, ONE registry of what is printed (tagged, per panel) and the gates every builder / label / draw helper goes through,
so 'the logic gates talk to each other': a name / logo / rating is printed once, nothing printed sits closer than GEO.safe to the trim, face print never crosses the seam, a printed sticker never covers a title / logo / baked title / face.
Pure Python (no numpy / PIL needed for the registry); the engine imports it and owns the one PRINT registry (reset per render).  API summary
  GEO                       geometry constants (spine_w 119, face_x0 123, safe 14 hard / 20 preferred, spine_label_w 91 ...)
  PRINT = Reg()             tagged registry: add / count / boxes / once / admit / classify / clamp / can_place / place / penalty / audit
  gate(box, text, tags,..)  the one call per printed thing: classify -> dedupe -> margin clamp -> register.  returns (dx, dy) shift to apply, or None = suppressed (a repeat)
  fit_text(..)              spine label fitting that never returns a string wider than its box (None = omit the label)
  ribbon_poly / ribbon_box  geometry of a 45 degree corner ribbon, flush to both edges that meet at the corner"""
import re
from types import SimpleNamespace


class _Geo(dict):
    __getattr__ = dict.__getitem__


GEO = _Geo(W=600, H=900,
           spine_w=119, spine_x1=119,        # SPW: spine width; the seam / crease line sits at 119..123
           face_x0=123,                      # FRONT0: first face pixel
           art_x0=126, art_y0=34, art_x1=594,  # AX0 / AY0 / AX1: default art window
           safe=14,                          # HARD trim margin (parallax / zoom ~3 % = 13 px): nothing printed closer, ribbons and bleeds excepted
           safe_pref=20,                     # preferred margin (old MARGIN): default placement of stickers
           spine_label_w=91,                 # 119 - 2 * 14: widest label on the spine
           spine_box=(14, 14, 105, 886),     # x0, y0, x1, y1 a spine print may occupy
           face_box=(123, 14, 586, 886),     # face print: never left of the seam, 14 px off the other three edges
           seam_gap=6)

SAFE, FACE_X0, SPINE_X1, W, H = GEO.safe, GEO.face_x0, GEO.spine_x1, GEO.W, GEO.H
TAGS = frozenset('title logo baked_title face studio dev rating players badge ribbon sticker emblem score vhs year catno barcode thumb tagline credit physical flush text'.split())
PROTECT = frozenset(('title', 'logo', 'baked_title', 'face'))                 # a printed sticker never covers these
EXEMPT = frozenset(('flush', 'bleed', 'ribbon'))                                # no margin / seam check: flush corner ribbons, full-bleed art, the cutout notch
STICKERS = frozenset(('sticker', 'ribbon', 'badge', 'studio', 'rating', 'emblem', 'score'))
DUP_RULES = {'studio': dict(cover=1), 'rating': dict(cover=1), 'players': dict(cover=1), 'badge': dict(cover=1), 'emblem': dict(cover=1), 'score': dict(cover=1),
             'title': dict(panel=1), 'logo': dict(panel=1)}
KIND_TAGS = {'burst': ('sticker', 'badge'), 'ribbon': ('ribbon', 'sticker', 'badge'), 'tape': ('sticker', 'physical'), 'rental sticker': ('sticker', 'physical'), 'studio mark': ('studio',), 'rating box': ('rating',),
             'emblem': ('emblem',), 'score stamp': ('score',), 'logo': ('logo', 'title'), 'thumb': ('thumb',), 'spine logo': ('logo', 'title'), 'cutout': ('bleed',),
             'extra credits': ('studio',)}                                    # step 5 item 4: the credits block reads 'A <studio> PRODUCTION': a studio print, once per cover like the studio mark
GENERIC = frozenset('GAMES GAME STUDIOS STUDIO ENTERTAINMENT INTERACTIVE PUBLISHING THE AND SOFTWARE DIGITAL PRODUCTIONS PRODUCTION PRESENTS INC LLC LTD GMBH CORP DESIGNED DEVELOPER PUBLISHER'.split())
SUFFIX = frozenset('INC INC. LLC LTD LTD. CO CO. GMBH S.A S.A. CORP CORP. CORPORATION ENTERTAINMENT INTERACTIVE PUBLISHING STUDIO STUDIOS GAME GAMES WORLDWIDE THE SOFTWARE DIGITAL PRODUCTIONS'.split())
BIG_TITLE = 26.        # typeset title text at least this tall counts as 'the title' for the once-per-panel rule (captions / credits that repeat title words do not)
TRACE = SimpleNamespace(supp=0, shift=(0., 0.))   # side channel for harnesses: how many prints the gates suppressed, and the (dx, dy) of the last gate() call


STOP = frozenset('BY OF AN IN ON TO AT OR AS IT IS ID_ A'.split())


def words(s, n=3):
    return [w for w in re.findall(r'[A-Z0-9]+', (s or '').upper()) if len(w) >= n or w.isdigit()]


def swords(s):
    """tokens of a studio name used for matching: 2+ letters (EA, ID) or 3+ digits, so that '2-4-6 HRS.' is not 'Studio 4'"""
    return {w for w in re.findall(r'[A-Z0-9]+', (s or '').upper()) if (len(w) >= 2 and not w.isdigit()) or len(w) >= 3}


def _area(b):
    return max(0., b[2] - b[0]) * max(0., b[3] - b[1])


def _ov(a, b):
    return _area((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))


def _gap(a, b):
    """(gap_x, gap_y) between two boxes (negative = overlap along that axis)"""
    return max(a[0], b[0]) - min(a[2], b[2]), max(a[1], b[1]) - min(a[3], b[3])


class Item:
    __slots__ = ('kind', 'box', 'panel', 'tags', 'owner', 'text', 'size', 'hard')

    def __init__(self, kind, box, panel, tags, owner='', text=None, size=0., hard=True):
        self.kind, self.box, self.panel, self.tags, self.owner, self.text, self.size, self.hard = kind, tuple(float(v) for v in box), panel, frozenset(tags), owner, text, size, hard

    def __repr__(self):
        return f'<{self.kind} {self.panel} {sorted(self.tags)} {[round(v) for v in self.box]} {self.text!r}>'


class Reg:
    """what has been printed on this cover, tagged, per panel.  One per render (reset in build_ink)."""

    def __init__(self):
        self.items = []; self.prot = None; self.mirror = None; self.sloppy = False; self.meta = {}; self.dropped = []
        self._tw = set(); self._sw = set(); self._bd = ''; self._rt = ''

    # ---- life cycle
    def reset(self, meta=None, prot=None, sloppy=False):
        """new cover.  meta: object / dict with title dev publisher badge rating; prot: callable -> [(box, weight, kind)] (baked-title boxes + faces in output pixels)"""
        self.items = []; self.dropped = []; self.sloppy = bool(sloppy)
        if prot is not None: self.prot = prot
        g = (lambda k: (meta.get(k, '') if isinstance(meta, dict) else getattr(meta, k, '')) or '') if meta is not None else (lambda k: '')
        self._tw = set(words(g('title'))); nm = g('dev') + ' ' + g('publisher'); self._sw = (swords(nm) - GENERIC - STOP - self._tw) or (swords(nm) - STOP - self._tw)
        self._bd = (g('badge') or '').strip().upper(); self._rt = (g('rating') or '').strip().upper()
        return self

    def panel_of(self, box):
        return 'spine' if (box[0] + box[2]) / 2. < SPINE_X1 else 'face'

    # ---- semantic tagging of printed text
    def classify(self, text):
        """tags a printed string carries, judged against the cover's own metadata"""
        t = (text or '').strip()
        if not t: return frozenset()
        ws = set(words(t)); u = t.upper(); out = set()
        if ws and ws <= self._tw: out.add('title')
        elif swords(t) & self._sw: out.add('studio')
        if self._bd and u == self._bd: out.add('badge')
        if self._rt and u == self._rt: out.add('rating')
        return frozenset(out)

    # ---- queries
    def count(self, tag, panel=None):
        return sum(1 for it in self.items if tag in it.tags and (panel in (None, 'any') or it.panel == panel))

    def boxes(self, tags, panel=None):
        tg = {tags} if isinstance(tags, str) else set(tags)
        return [it.box for it in self.items if it.tags & tg and (panel in (None, 'any') or it.panel == panel)]

    def once(self, tag, panel='any'):
        """True while nothing carrying `tag` has been printed (on `panel`, default the whole cover)"""
        return self.count(tag, panel) == 0

    def protected(self):
        """[(box, weight, tag)] of everything a sticker must keep off: registered title / logo prints + baked titles and faces from the provider"""
        out = [(it.box, 1.5 if 'face' in it.tags else 2., next(iter(it.tags & PROTECT))) for it in self.items if it.tags & PROTECT and it.panel == 'face']
        if self.prot is not None:
            try: out += [(b, w_, k) for b, w_, k in self.prot()]
            except Exception: pass
        return out

    # ---- registration
    def add(self, kind, box, *, panel=None, tags=(), owner='', text=None, size=0., hard=True):
        tg = set(tags) | set(KIND_TAGS.get(kind, ())) | set(self.classify(text) if text else ())
        it = Item(kind, box, panel or self.panel_of(box), tg, owner, text, size, hard)
        for o in self.items:                                                      # an echo of an existing print (shadow / glow / per-char draw) is not a second print
            if o.kind == it.kind and o.text == it.text and o.panel == it.panel and _ov(o.box, it.box) > .4 * min(_area(o.box), _area(it.box)) > 0:
                o.box = (min(o.box[0], it.box[0]), min(o.box[1], it.box[1]), max(o.box[2], it.box[2]), max(o.box[3], it.box[3])); o.tags = o.tags | it.tags; return o
        self.items.append(it)
        if self.mirror is not None:
            try: self.mirror(it)
            except Exception: pass
        return it

    def _same_print(self, it, box, text, tag):
        """is a new print part of the existing print `it` (an echo / shadow copy of it, or the next line of the same wrapped name / title) and not a repeat"""
        if text and it.text and text == it.text and _ov(it.box, box) > .3 * min(_area(it.box), _area(box)): return True
        if not text or not it.text or tag not in ('studio', 'title'): return False
        if tag == 'studio' and set(words(text)) & set(words(it.text)): return False             # the same name again = a repeat, never a continuation
        if self.panel_of(box) != it.panel: return False
        gx, gy = _gap(box, it.box); th = min(box[2] - box[0], box[3] - box[1], it.box[2] - it.box[0], it.box[3] - it.box[1])
        return (gy <= 1.3 * th and gx < -.25 * min(box[2] - box[0], it.box[2] - it.box[0])) or (gx <= 1.3 * th and gy < -.25 * min(box[3] - box[1], it.box[3] - it.box[1]))

    def admit(self, tags, box, text=None, size=0.):
        """duplicate gate (DUP_RULES): may a print carrying `tags` be added?  False = a repeat -> draw nothing"""
        tg = set(tags); pn = self.panel_of(box)
        for t in tg & {'studio', 'rating', 'players', 'badge', 'score', 'emblem'}:
            ex = [it for it in self.items if t in it.tags]
            if ex and not any(self._same_print(it, box, text, t) for it in ex): return False
        big = ('logo' in tg) or ('title' in tg and text and size >= BIG_TITLE)                            # the title (typeset or logo) once per panel
        if big:
            ex = [it for it in self.items if it.panel == pn and (('logo' in it.tags) or ('title' in it.tags and it.size >= BIG_TITLE))]
            if ex and not any(self._same_print(it, box, text, 'title') for it in ex): return False
        return True

    # ---- geometry
    def clamp(self, box, panel=None):
        """(dx, dy) that moves `box` inside its panel box (>= GEO.safe from the trim, face print right of the seam); an axis the box cannot fit in is left alone"""
        pn = panel or self.panel_of(box); bx0, by0, bx1, by1 = GEO.spine_box if pn == 'spine' else GEO.face_box; dx = dy = 0.
        tol = 2. if pn == 'spine' else 0.                                            # the 4 px gutter up to the seam is tolerated on the spine
        if box[2] - box[0] <= bx1 - bx0 + tol + 1e-6:
            if box[0] < bx0: dx = bx0 - box[0]
            elif box[2] > bx1 + tol: dx = bx1 + tol - box[2]
        if box[3] - box[1] <= by1 - by0 + 1e-6:
            if box[1] < by0: dy = by0 - box[1]
            elif box[3] > by1: dy = by1 - box[3]
        return dx, dy

    def penalty(self, rect, extra=(), physical=False):
        """overlap of `rect` with protected boxes and already printed stickers / text, as a fraction of rect's area (face 1.5, title 1, printed element 2); a physical sticker on a sloppy cover ignores all of it"""
        if physical and self.sloppy: return 0.
        a = max(_area(rect), 1.)
        pen = sum(w_ * _ov(rect, b) / max(min(a, _area(b)), 1.) for b, w_, _ in self.protected())
        pen += sum(2. * _ov(rect, it.box) / a for it in self.items if it.panel == 'face' and not (it.tags & PROTECT)) + sum(2. * _ov(rect, r) / a for r in extra)
        return pen

    def can_place(self, kind, box, *, panel=None, tags=(), physical=False, allow=(), text=None, size=0.):
        """(ok, reasons).  Checks in order: margin / seam, protected prints, other stickers, duplicate caps.  `allow` lists reasons to ignore ('margin', 'cover', 'sticker', 'dup', 'seam')"""
        tg = set(tags) | set(KIND_TAGS.get(kind, ())) | set(self.classify(text) if text else ()); pn = panel or self.panel_of(box); why = []
        if not (EXEMPT & tg) and 'margin' not in allow:
            dx, dy = self.clamp(box, pn)
            if dx or dy: why.append('margin')
        if pn == 'face' and box[0] < FACE_X0 - 1e-6 and 'seam' not in allow and 'ribbon' not in tg: why.append('seam')
        if STICKERS & tg and not (physical and self.sloppy) and 'cover' not in allow:
            a = max(_area(box), 1.)
            if any(_ov(box, b) / max(min(a, _area(b)), 1.) > .05 for b, _, _ in self.protected()): why.append('cover')
        if 'sticker' not in allow and (STICKERS & tg):
            if any(it.panel == pn == 'face' and (STICKERS & it.tags) and _ov(box, it.box) > .05 * min(_area(box), _area(it.box)) for it in self.items): why.append('sticker')
        if 'dup' not in allow and not self.admit(tg, box, text, size): why.append('dup')
        return (not why), why

    def place(self, w, h, cands, *, kind='sticker', tags=(), panel='face', physical=False, drop_at=.2, extra=(), allow=()):
        """the corner search of slot(): rect (x, y, x+w, y+h) of the candidate (x, y) in `cands` that buries the least, honouring the margin / duplicate gates; None when even the best buries more than drop_at"""
        best = None
        for i, c_ in enumerate(cands):
            x, y = c_[0], c_[1]; rank = c_[2] if len(c_) > 2 else i; rc = (x, y, x + w, y + h); ok, why = self.can_place(kind, rc, panel=panel, tags=tags, physical=physical, allow=tuple(allow) + ('cover', 'sticker', 'margin'))
            if not ok: continue
            pen = self.penalty(rc, extra, physical) + rank * .01
            if best is None or pen < best[0]: best = (pen, rc)
        return best[1] if best and best[0] < drop_at else None

    def audit(self):
        """findings in the shape of the engine's lint (dicts with type / what / by ...): margin, seam, duplicates, covered"""
        out = []
        for it in self.items:
            if it.tags & EXEMPT: continue
            dx, dy = self.clamp(it.box, it.panel)
            if abs(dx) > .5 or abs(dy) > .5: out.append(dict(type='margin', by=it.kind, side='any', px=int(round(min(abs(dx), abs(dy)) if dx and dy else abs(dx or dy)))))
            if it.panel == 'face' and it.box[0] < FACE_X0 - .5 and 'ribbon' not in it.tags: out.append(dict(type='seam', by=it.kind))
        sp_ = [it for it in self.items if it.panel == 'spine' and it.kind != 'cutout']
        for i_, a_ in enumerate(sp_):                                                                          # two prints on the spine sharing pixels (a long spine title running into the studio name: Dark Souls III / FromSoftware, Persona 5 Royal / Atlus)
            for b_ in sp_[i_ + 1:]:
                if _ov(a_.box, b_.box) > .15 * min(_area(a_.box), _area(b_.box)): out.append(dict(type="spine-overlap", by=a_.kind, with_=b_.kind))
        for t, r in DUP_RULES.items():
            if 'cover' in r:
                ex = [it for it in self.items if t in it.tags]
                if len(ex) > r['cover'] and not all(self._same_print(ex[0], it.box, it.text, t) for it in ex[1:]): out.append(dict(type='duplicate', what=t, n=len(ex)))
        for it in self.items:
            if STICKERS & it.tags and not (it.tags & PROTECT) and not ('physical' in it.tags and self.sloppy):
                for b, _, k in self.protected():
                    if _ov(it.box, b) > .08 * min(_area(it.box), _area(b)): out.append(dict(type='covered', what=k, by=it.kind)); break
        return out


PRINT = Reg()


def gate(box, text=None, tags=(), kind='text', panel=None, flush=False, size=0., owner='', reg=PRINT):
    """THE gate every printed thing goes through.  box = where it is about to be drawn (canvas px).  Returns (dx, dy) to add to the draw position, or None when the print is a repeat of one already on the cover (draw nothing).
    The print is registered at its final position, with the tags its text / kind imply."""
    tg = set(tags) | set(KIND_TAGS.get(kind, ())) | (set(reg.classify(text)) if text else set()); pn = panel or reg.panel_of(box)
    if flush: tg.add('flush')
    if not reg.admit(tg, box, text, size): TRACE.supp += 1; reg.dropped.append((kind, text, sorted(tg), pn)); return None
    dx, dy = (0., 0.) if tg & EXEMPT else reg.clamp(box, pn)
    reg.add(kind, (box[0] + dx, box[1] + dy, box[2] + dx, box[3] + dy), panel=pn, tags=tg, owner=owner, text=text, size=size)
    TRACE.shift = (dx, dy); return dx, dy


# ---------------------------------------------------------------- spine labels that always fit
def fit_text(text, box_w, hi, lo, measure, *, sp=0, readable=10, name=True):
    """(text, size) of a label that fits `box_w` or None (omit the label).  `measure(text, size, sp)` -> width in px.
    Candidates in order: as is; without parentheticals; without whole-word corporate tokens (INC LLC ENTERTAINMENT ...); the first word; the initialism of the stripped name; first. The first candidate that fits at
    >= `readable` px wins, else the first that fits at `lo`; last resort a word-boundary cut + ellipsis at `lo`.  Never wider than box_w."""
    t0 = re.sub(r'\s+', ' ', (text or '').strip())
    if not t0: return None
    cands = [t0]
    if name:
        nop = re.sub(r'\s*\([^)]*\)', '', t0).strip(); nop and cands.append(nop)
        toks = (nop or t0).split(); st = [w for w in toks if w.strip('.,').upper() not in SUFFIX] or toks
        cands.append(' '.join(st))
        if len(st) > 1: cands += [st[0], ''.join(w[0] for w in st if w[0].isalnum()).upper()]
        for n in range(len(st) - 1, 1, -1): cands.append(' '.join(st[:n]))
    seen = []; [seen.append(c) for c in cands if c and c not in seen]
    def best(c, floor):
        for s in range(hi, floor - 1, -1):
            if measure(c, s, sp) <= box_w: return s
        return None
    lo_r = max(lo, readable)
    for c in seen:
        s = best(c, lo_r)
        if s: return c, s
    for c in seen:
        s = best(c, lo)
        if s: return c, s
    ws = seen[1 if len(seen) > 1 else 0].split()
    for n in range(len(ws), 0, -1):
        c = ' '.join(ws[:n]) + '…'
        if measure(c, lo, sp) <= box_w: return c, lo
    return None


# ---------------------------------------------------------------- corner ribbons
def ribbon_box(side, x0=None, x1=None, y0=0., reach=112.):
    """bbox of a corner ribbon hanging off the top-left (`x0` = face edge, default the seam) or top-right (`x1` = W) corner: flush to both edges that meet there"""
    return (x0 if x0 is not None else FACE_X0, y0, (x0 if x0 is not None else FACE_X0) + reach, y0 + reach) if side == 'tl' else ((x1 if x1 is not None else W) - reach, y0, x1 if x1 is not None else W, y0 + reach)


def ribbon_poly(side, x0=None, x1=None, y0=0., L=150., wd=26., off=46.):
    """the band's quad CLIPPED to the corner box (list of points): centre at (corner + off, corner + off), 45 degrees, width wd.  Its two long edges end exactly on the face edge and the top trim"""
    cx0 = x0 if x0 is not None else FACE_X0; cx1 = x1 if x1 is not None else W; r = wd / 2. * 2 ** .5
    if side == 'tl': a, b = off * 2 - r, off * 2 + r; return [(cx0 + a, y0), (cx0 + b, y0), (cx0, y0 + b), (cx0, y0 + a)]
    a, b = off * 2 - r, off * 2 + r; return [(cx1 - a, y0), (cx1 - b, y0), (cx1, y0 + b), (cx1, y0 + a)]


# ---------------------------------------------------------------- PIL glue: a draw whose text() goes through the gate
def canvas_scale(im):
    """1..4 when `im` (PIL Image or ImageDraw) is the sleeve canvas or a k-times supersampled one (W*k x H*k), else 0"""
    sz = getattr(im, 'size', None) or getattr(getattr(im, 'im', None), 'size', None)
    if not sz: return 0
    k = sz[0] / W
    return int(k) if k in (1, 2, 3, 4) and sz[1] == H * k else 0


def guard_imagedraw(ID):
    """returns a stand-in for PIL's ImageDraw module whose Draw(canvas) is a draw with a gated text(): every string printed straight on the sleeve is classified (title / studio / rating / badge),
    de-duplicated (a studio / rating / badge once per cover, the title once per panel), kept GEO.safe off the trim and registered.  Draws on other images (temp layers) are plain PIL draws."""
    class GuardedDraw(ID.ImageDraw):
        _lock = 0

        def text(self, xy, text, fill=None, font=None, anchor=None, *a, **k):
            if not self._lock and isinstance(text, str) and text.strip():
                s = canvas_scale(self)
                if s:
                    try: bb = self.textbbox(xy, text, font=font, anchor=anchor); fs = getattr(font or self.getfont(), 'size', 0)
                    except Exception: bb = None
                    if bb is not None:
                        g = gate(tuple(v / s for v in bb), text, kind='text', size=fs / s)
                        if g is None: return
                        xy = (xy[0] + g[0] * s, xy[1] + g[1] * s)
            return super().text(xy, text, fill, font, anchor, *a, **k)
    ns = SimpleNamespace(**{n: getattr(ID, n) for n in dir(ID) if not n.startswith('__')})
    ns.Draw = lambda im, mode=None: GuardedDraw(im, mode) if canvas_scale(im) else ID.Draw(im, mode); ns.GuardedDraw = GuardedDraw
    return ns
