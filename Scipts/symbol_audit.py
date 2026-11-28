#!/usr/bin/env python3
"""Duplicate-symbol audit (read-only: monkeypatches vhs_engine IN MEMORY, never edits it).
Records every printed symbol (emblem kinds, make_emblem, rings_logo, starburst, rating_box, score_stamp, studio_mark, code_chip, hq_chip, ultra_chip,
barcode, rec_table, boxed 'VHS/HQ' boxes, 'VHS' text) with its output-px position during real renders, then counts per family the covers where the same
symbol (or the same symbol CLASS) appears on the spine AND on the front within RADIUS px, or twice on one side.
  python symbol_audit.py --static                       call-site map per family builder (AST, transitive through helpers)
  python symbol_audit.py --sweep natural --seeds 8      24 corpus games x 8 seeds, art_direct as shipped
  python symbol_audit.py --sweep family --seeds 2       every family forced (pool families) x 24 games x seeds, natural labels
  python symbol_audit.py --sweep emblem --seeds 1       every family forced + front 'emblem' label locked on (worst case for the globe-next-to-globe bug)
  SYMBOL_AUDIT_FIX=1 env var simulates the proposed fixes (re-run to see 0%)
  --workers N (spawn pool, default 6)   --json PATH (raw rows)   --radius 260"""
import os, sys, json, glob, math, time, argparse, collections, tempfile, zlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
FRONT0, W, H = 123, 600, 900
EV = []; CUR = {}
TARGETS = ('emblem', 'make_emblem', 'rings_logo', 'starburst', 'rating_box', 'score_stamp', 'studio_mark', 'code_chip', 'hq_chip', 'ultra_chip', 'barcode', 'barcode_v', 'rec_table', 'boxed', 'new_ribbon')

def _site():
    """(function, lineno) of the vhs_engine frame that called a wrapper"""
    f = sys._getframe(2)
    while f is not None:
        if f.f_code.co_filename.endswith('vhs_engine.py') or (os.sep + 'engine' + os.sep) in f.f_code.co_filename: return f.f_code.co_name, f.f_lineno      # the engine is split into Scipts/engine/ (codebase pass step 4)
        f = f.f_back
    return '?', 0

def _ev(sym, x, y, w, h, line, fn, **kw): EV.append(dict(sym=sym, x=float(x), y=float(y), w=float(w), h=float(h), line=line, fn=fn, **kw))

def install():
    import vhs_engine as v
    from PIL import Image, ImageDraw
    if getattr(v, '_audit_on', False): return v
    v._audit_on = True; orig_paste = Image.Image.paste

    def tagged(name, keyfn):                      # symbol is an RGBA image pasted later: tag it, emit the event at paste time (position = paste box)
        orig = getattr(v, name)
        def w(*a, **k):
            r = orig(*a, **k); fn, ln = _site(); r.info['_sym'] = (keyfn(a, k), ln, fn); return r
        v.tune(name, w)
    tagged('emblem', lambda a, k: 'emblem:' + str(a[0] if a else k.get('kind')))
    tagged('make_emblem', lambda a, k: 'make_emblem')
    tagged('starburst', lambda a, k: 'starburst'); tagged('rating_box', lambda a, k: 'rating_box'); tagged('score_stamp', lambda a, k: 'score_stamp'); tagged('studio_mark', lambda a, k: 'studio_mark')

    def paste(self, im, box=None, mask=None):
        for o in (im, mask):
            if isinstance(o, Image.Image) and '_sym' in o.info and self.size == (W, H):
                s, ln, fn = o.info['_sym']; x, y = (box[0], box[1]) if box else (0, 0); _ev(s, x, y, o.width, o.height, ln, fn); break
        return orig_paste(self, im, box, mask)
    Image.Image.paste = paste

    def direct(name, geom):                       # drawn straight through ImageDraw: position comes from the call args
        orig = getattr(v, name)
        def w(*a, **k):
            r = orig(*a, **k); fn, ln = _site(); g = geom(a, k, r)
            if g: _ev(name, *g, ln, fn)
            return r
        v.tune(name, w)
    direct('rings_logo', lambda a, k, r: (a[2] - a[4] * 1.95, a[3] - a[4], a[4] * 3.9, a[4] * 2))
    direct('code_chip', lambda a, k, r: (a[1][0], a[1][1], r[0], r[1]))
    direct('hq_chip', lambda a, k, r: (a[1], a[2], k.get('w', a[5] if len(a) > 5 else 74), k.get('h', a[6] if len(a) > 6 else 38)))
    direct('ultra_chip', lambda a, k, r: (a[1], a[2], a[3], a[4]))
    direct('barcode', lambda a, k, r: (a[1], a[2], a[3], a[4]))
    direct('barcode_v', lambda a, k, r: (a[1], a[2], a[4], a[3]))
    direct('rec_table', lambda a, k, r: (a[1], a[2], a[3], 44))
    direct('boxed', lambda a, k, r: (a[2][0], a[2][1], a[2][2] - a[2][0], a[2][3] - a[2][1]))

    orig_spaced = v.spaced
    def spaced(d, xy, text, *a, **k):
        if isinstance(text, str) and text.strip().upper() == 'VHS':
            fn, ln = _site(); sc = d.im.size[0] / W; wd = 30; x = xy[0] - (wd / 2 if (a[3:4] == ('m',) or k.get('anchor') == 'm') else 0); _ev('vhs_text', x / sc, xy[1] / sc - 8, wd / sc, 16 / sc, ln, fn)
        return orig_spaced(d, xy, text, *a, **k)
    v.tune('spaced', spaced)
    orig_text = ImageDraw.ImageDraw.text
    def text(self, xy, text_, *a, **k):
        if isinstance(text_, str) and text_.strip().upper() == 'VHS':
            fn, ln = _site(); sc = self.im.size[0] / W; _ev('vhs_text', xy[0] / sc - 15, xy[1] / sc - 8, 30, 16, ln, fn)
        return orig_text(self, xy, text_, *a, **k)
    ImageDraw.ImageDraw.text = text

    orig_bi = v.build_ink
    def build_ink(art, m, st, pal, plan, n, seed):
        EV.clear(); CUR.update(family=st.family, labels=tuple(st.labels), title=m.title, dev=m.dev); return orig_bi(art, m, st, pal, plan, n, seed)
    v.tune('build_ink', build_ink)
    if os.environ.get('SYMBOL_AUDIT_FIX'):        # simulate the proposed patches (docs/SYMBOL-DUPLICATES.md) by dropping the redundant front label per family, in memory only
        from dataclasses import replace
        DROP = {'emblem': ('wrap', 'noir'), 'rating': ('colorspine',), 'burst': ('kids',), 'studio': ('collector', 'paperprint')}; orig_al = v.apply_labels
        def apply_labels(ink, m, st, pal): return orig_al(ink, m, replace(st, labels=tuple(l for l in st.labels if st.family not in DROP.get(l, ()))), pal)
        v.tune('apply_labels', apply_labels)
    return v

def _init():
    import cv2; cv2.setNumThreads(1); install()

def job(a):
    i, off, mode, fam = a; import bench, vhs_engine as v
    cap, meta = bench.load(i); seed = i + off
    pool = {}
    if mode in ('family', 'emblem'): pool['families'] = [fam]
    if mode == 'emblem': pool['lock'] = {'labels': ('emblem',)}
    st = v.art_direct(cap, meta, seed, pool=pool or None); EV.clear(); v.render(cap, meta, seed, st, dict(scan=bench.load_scan(i)))
    k_ = v.EMBLEMS[zlib.crc32((meta.dev or meta.title).encode()) % len(v.EMBLEMS)]
    return dict(i=i, off=off, mode=mode, fam=CUR.get('family', st.family), labels=list(CUR.get('labels', st.labels)), title=meta.title, emblem_kind=k_, ev=list(EV))

# ------------------------------------------------------------------ analysis
def classes(sym):
    c = []
    if sym.startswith('emblem:') or sym == 'make_emblem': c.append('round_emblem')
    if sym in ('rings_logo', 'emblem:ring'): c.append('rings')
    if sym in ('barcode', 'barcode_v'): c.append('barcode')
    return c or [sym]

def side(e): return 'S' if e['x'] + e['w'] / 2 < FRONT0 else 'F'
def ctr(e): return e['x'] + e['w'] / 2, e['y'] + e['h'] / 2

def cover_pairs(ev, radius):
    """-> dict flag -> set of pair labels for this cover"""
    out = collections.defaultdict(set)
    for a in range(len(ev)):
        for b in range(a + 1, len(ev)):
            e, f = ev[a], ev[b]; (x1, y1), (x2, y2) = ctr(e), ctr(f); dist = math.hypot(x1 - x2, y1 - y2)
            if dist > radius: continue
            sa, sb = side(e), side(f); cross = sa != sb
            lab = ' ~ '.join(sorted(f"{q['sym']}@{q['line']}({side(q)})" for q in (e, f)))
            if e['sym'] == f['sym']: out['exact_cross' if cross else 'exact_same_side'].add(lab)
            elif set(classes(e['sym'])) & set(classes(f['sym'])): out['class_cross' if cross else 'class_same_side'].add(lab)
            if cross and 'round_emblem' in classes(e['sym']) and 'round_emblem' in classes(f['sym']): out['round_emblem_cross'].add(lab)
    return out

def analyze(rows, radius):
    fams = sorted({r['fam'] for r in rows}); print(f'covers: {len(rows)}   radius: {radius}px   spine = centre x < {FRONT0}')
    print(f"{'family':<11}{'n':>5} {'exact_cross%':>13} {'class_cross%':>13} {'emblem_cross%':>14} {'exact_same_side%':>17} {'class_same_side%':>17}")
    detail = {}
    for f in fams:
        rs = [r for r in rows if r['fam'] == f]; fl = collections.Counter(); lab = collections.defaultdict(collections.Counter)
        for r in rs:
            cp = cover_pairs(r['ev'], radius)
            for k, s in cp.items():
                if s: fl[k] += 1
                for l in s: lab[k][l] += 1
        n = len(rs); pc = lambda k: f'{100 * fl[k] / n:5.1f}'
        print(f"{f:<11}{n:>5} {pc('exact_cross'):>13} {pc('class_cross'):>13} {pc('round_emblem_cross'):>14} {pc('exact_same_side'):>17} {pc('class_same_side'):>17}"); detail[f] = (n, lab)
    print('\n--- pair detail (percent of that family\'s covers; sym@creation-line(side S=spine F=front))')
    for f in fams:
        n, lab = detail[f]
        for k in ('exact_cross', 'class_cross', 'exact_same_side', 'class_same_side'):
            for l, c in lab[k].most_common(6): print(f'  {f:<10} {k:<16} {100 * c / n:5.1f}%  ({c}/{n})  {l}')
    print('\n--- symbol inventory per family: sym@line side -> % of covers drawing it')
    for f in fams:
        rs = [r for r in rows if r['fam'] == f]; cnt = collections.Counter()
        for r in rs:
            for k in {(e['sym'], e['line'], side(e)) for e in r['ev']}: cnt[k] += 1
        print(f'  {f} (n={len(rs)}): ' + '; '.join(f"{s}@{l}{sd} {100 * c / len(rs):.0f}%" for (s, l, sd), c in sorted(cnt.items(), key=lambda t: (t[0][2], t[0][1]))))
    # front-label emblem vs spine
    lab_rows = [r for r in rows if any(e['fn'] == 'apply_labels' and e['sym'].startswith('emblem:') for e in r['ev'])]
    print(f'\nfront label emblem drawn on {len(lab_rows)}/{len(rows)} covers; kind histogram:', dict(collections.Counter(e['sym'] for r in lab_rows for e in r['ev'] if e['fn'] == 'apply_labels' and e['sym'].startswith('emblem:'))))

def static_map():
    import ast, re
    import engine                                  # the engine is split over Scipts/engine/: lines below are file:line in those files
    funcs, where, bl = {}, {}, None
    for p in engine.source_files():
        tree = ast.parse(open(p, encoding='utf-8').read()); short = os.path.basename(p)[:-3]
        for n in tree.body:
            if isinstance(n, ast.FunctionDef): funcs[n.name] = n; where[n.name] = short
            if isinstance(n, ast.Assign) and any(getattr(t, 'id', '') == 'BUILDERS' for t in n.targets): bl = {k.value: v.id for k, v in zip(n.value.keys, n.value.values)}
    def sites(fn, seen):
        res = []
        for n in ast.walk(funcs[fn]):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
                nm = n.func.id
                if nm in TARGETS: res.append((n.lineno, nm, fn))
                elif nm in funcs and nm not in seen and nm != fn and nm not in bl.values(): seen.add(nm); res += sites(nm, seen)
            if isinstance(n, ast.Constant) and n.value == 'VHS': res.append((n.lineno, "'VHS'", fn))
        return res
    for fam, fn in bl.items():
        s = sorted(set(sites(fn, {fn}))); print(f'{fam:<11} {fn} ({where[fn]}:{funcs[fn].lineno})  ' + ', '.join(f'{nm}@{where[f]}:{ln}' + ('' if f == fn else f'[{f}]') for ln, nm, f in s))
    s = sorted(set(sites('apply_labels', {'apply_labels'}))); print('apply_labels (all families, runs after builder): ' + ', '.join(f'{nm}@{where[f]}:{ln}' for ln, nm, f in s))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--static', action='store_true'); ap.add_argument('--sweep', choices=['natural', 'family', 'emblem']); ap.add_argument('--seeds', type=int, default=8)
    ap.add_argument('--workers', type=int, default=6); ap.add_argument('--radius', type=float, default=260); ap.add_argument('--json'); ap.add_argument('--load'); ap.add_argument('--only', nargs='*', type=int); ap.add_argument('--families', nargs='*'); a = ap.parse_args()
    if a.static: static_map(); return
    if a.load: analyze(json.load(open(a.load)), a.radius); return
    import bench
    ids = sorted(int(os.path.splitext(os.path.basename(p))[0]) for p in glob.glob(os.path.join(bench.ROOT, 'capsules', '*.jpg')))
    if a.only: ids = [i for i in ids if i in a.only]
    import vhs_engine as v0
    fams = a.families or list(v0.BUILDERS)
    jobs = [(i, o, 'natural', None) for i in ids for o in range(a.seeds)] if a.sweep == 'natural' else [(i, o, a.sweep, f) for f in fams for i in ids for o in range(a.seeds)]
    print(f'{len(jobs)} renders, {a.workers} workers'); t0 = time.perf_counter(); import multiprocessing as mp
    if a.workers <= 1: _init(); rows = [job(j) for j in jobs]
    else:
        with mp.get_context('spawn').Pool(a.workers, initializer=_init) as p: rows = p.map(job, jobs, chunksize=4)
    print(f'done in {time.perf_counter() - t0:.0f}s')
    out = a.json or os.path.join(tempfile.gettempdir(), f'symbol_audit_{a.sweep}.json'); json.dump(rows, open(out, 'w')); print('raw rows ->', out)
    analyze(rows, a.radius)

if __name__ == '__main__': main()
