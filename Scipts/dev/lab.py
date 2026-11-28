#!/usr/bin/env python3
"""ONE dev command (codebase pass, step 0). Replaces hand-made one-off scripts for the common loops.

  python Scipts/dev/lab.py render <game> [--seed N] [--style field=value ...] [--set module.NAME=value ...] [--crop x0,y0,x1,y1] [--zoom Z] [--out file.png]
  python Scipts/dev/lab.py why    <game> [--seed N] [--style ...] [--set ...] [--full]   what each render stage saw and chose (the trace), NOTES, LINT
  python Scipts/dev/lab.py ab     <game> --set module.NAME=A,B [--seed N] [--crop ..] [--zoom Z]   same cover twice (constant = A, then B), side by side
  python Scipts/dev/lab.py sweep  [--seeds 7,19,41] [--keys a,b,c]                  every new8 game x seeds: errors + timing (no sheets)
  python Scipts/dev/lab.py parity [--save]                                          rebaseline.py --check (or re-save after a deliberate look change)
  python Scipts/dev/lab.py consts [filter]                                          list the named tunable constants of the engine modules
  python Scipts/dev/lab.py docs   [--check]                                         regenerate every doc made from the code (ENGINE-MAP, PIPELINE A, style table, VARIABLES-REGISTRY)
  python Scipts/dev/lab.py tools  [filter]                                          every script in Scipts/, grouped by what it is for, with its one-line purpose

<game> is a new8 key (Cuphead), a corpus appid (620), or a ref55 key. Style values are parsed as JSON when they can be (true, 3, [1,2]), else kept as text.
`--set` assigns a module constant for this run only; modules: engine (vhs_engine), wear (wear_decals), models (vhs_models). Never saved anywhere."""
import os, sys, json, time, argparse, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.normpath(os.path.join(HERE, '..'))
if SC not in sys.path: sys.path.insert(0, SC)
MODS = {'engine': 'vhs_engine', 'wear': 'wear_decals', 'models': 'vhs_models'}

def _val(s):
    try: return json.loads(s)
    except Exception: return s

def _put(m, name, value):
    """set an attribute; engine names go through engine.tune (they live in Scipts/engine/ modules, the facade only re-exports)"""
    if m.__name__ == 'vhs_engine': return m.tune(name, value)
    old = getattr(m, name); setattr(m, name, value); return old

def set_tunable(spec):
    """'wear.INKSHIFT=0' -> set the constant on the module that OWNS it (a re-export would be a stale copy: see CODEBASE-PASS 7.3.2). Returns (module, name, old)"""
    import importlib
    key, val = spec.split('=', 1); mod, name = key.split('.', 1); m = importlib.import_module(MODS.get(mod, mod))
    if not hasattr(m, name): raise SystemExit(f'{key}: no such constant in {m.__name__}')
    old = _put(m, name, _val(val)); return m, name, old

def item(game, seed, style):
    try: key = int(game); src = 'corp'
    except ValueError:
        import new8; src = 'new' if game in new8.GAMES else 'ref'; key = game
    return {'src': src, 'key': key, 'seed': seed, 'style': style}

def render_one(game, seed, style):
    import review_sheet as rs
    im, fam = rs.render_item(item(game, seed, style)); return im.convert('RGB'), fam

def _style(a): return {k: _val(v) for k, v in (kv.split('=', 1) for kv in (a.style or []))}

def _view(im, crop, zoom):
    from PIL import Image
    if crop: x0, y0, x1, y1 = [int(x) for x in crop.split(',')]; im = im.crop((x0, y0, x1, y1))
    if zoom and zoom != 1: im = im.resize((int(im.width * zoom), int(im.height * zoom)), Image.LANCZOS)
    return im

def cmd_render(a):
    for s in a.set or []: set_tunable(s)
    t = time.time(); im, fam = render_one(a.game, a.seed, _style(a)); im = _view(im, a.crop, a.zoom)
    out = a.out or os.path.join(os.environ.get('TEMP', '.'), f'lab_{a.game}_s{a.seed}.png'); im.save(out); print(f'{a.game} seed {a.seed} family {fam} {time.time() - t:.1f}s -> {out} {im.size}')

def _short(x, n=150):
    if hasattr(x, 'shape'): return f'<array {x.shape}>'
    if hasattr(x, 'size') and hasattr(x, 'mode'): return f'<image {x.size}>'
    r = repr(x); return r if len(r) <= n else r[:n] + '...'

def ad_line(e):
    """one AD_LOG entry as one readable line"""
    c, k = e['choice'], e['kind']; pc = lambda x: f'{x:.0%}' if x >= .01 or x == 0 else '<1%'
    if k == 'pick':
        top = sorted(e['odds'].items(), key=lambda kv: -kv[1]); odds = ', '.join(f'{o} {pc(p)}' for o, p in top[:6] if p > 0) + (f' +{sum(1 for _, p in top[6:] if p > 0)} more' if sum(1 for _, p in top[6:] if p > 0) else '')
        rules = '; '.join(f'{w} ({", ".join(f"{o} x{m:g}" for o, m in list(h.items())[:5])}{" ..." if len(h) > 5 else ""})' for w, h in e['rules'])
        return f'{c:<22} -> {_short(e["result"], 40):<14} weighted: {odds}' + (f'\n{"":<26}rules that changed the odds: {rules}' if rules else '')
    if k == 'roll': return f'{c:<22} -> {"yes" if e["result"] else "no":<14} chance {pc(e["chance"])}: {e["why"]}'
    if k == 'amount': return f'{c:<22} -> {e["result"]:<14.2f} uniform {e["range"][0]:.2f}-{e["range"][1]:.2f}'
    if k == 'split': return f'{c:<22} -> {_short(e["result"], 40):<14} one roll: ' + ', '.join(f'{o} below {u:g}' for o, u in e['bands'][:-1]) + f', else {e["bands"][-1][0]}'
    if k == 'choose': return f'{c:<22} -> {_short(e["result"], 40):<14} one of {e["n"]} (equal odds): {e["why"]}'
    facts = {x: y for x, y in e.items() if x not in ('choice', 'kind', 'why', 'at')}
    return f'{c:<22} fixed: ' + '  '.join(f'{x}={_short(y, 70)}' for x, y in facts.items())

def cmd_why(a):
    import vhs_engine as v
    for s in a.set or []: set_tunable(s)
    im, fam = render_one(a.game, a.seed, _style(a))
    from engine.pipeline import STAGES
    if v.AD_LOG: print('ART DIRECTOR (each choice: how it was decided, the odds after the rules, the roll; Docs/guides/AD-MAP.md):'); [print(('  WHILE PRINTING (render-time choices, AD-MAP A7):\n' if e['at'] == 'render' and (i == 0 or v.AD_LOG[i - 1]['at'] != 'render') else '') + '  ' + ad_line(e)) for i, e in enumerate(v.AD_LOG)]
    else: print('ART DIRECTOR: not run (every field was given)')
    print('printed family:', fam); print('STAGES (render order; what each saw and chose; descriptions: Docs/guides/PIPELINE.md A):')
    for i, (st, facts) in enumerate(v.TRACE, 1): print(f'  {i:2} {st:<14}' + '  '.join(f'{k}={_short(x, 90)}' for k, x in facts.items()) + ('' if st in STAGES else '   (not in STAGES)'))
    print('NOTES (fallbacks / refusals):'); [print('  ', n) for n in v.NOTES] or print('   none')
    print('LINT:', v.LINT or 'clean')
    if a.full: print('LAYOUT:'); [print(f'   {k}: {_short(v_)}') for k, v_ in v.LAYOUT.items()]; print('FOCUS keys:', {k: (type(x).__name__) for k, x in v.FOCUS.items()})

def cmd_ab(a):
    from PIL import Image, ImageDraw
    if not a.set or ',' not in a.set[0].split('=', 1)[1]: raise SystemExit('ab needs --set module.NAME=A,B')
    spec = a.set[0]; key, vals = spec.split('=', 1); A, B = vals.split(',', 1); cells = []
    for val in (A, B):
        m, name, old = set_tunable(f'{key}={val}')
        try: im, fam = render_one(a.game, a.seed, _style(a)); cells.append((_view(im, a.crop, a.zoom), f'{key}={val}'))
        finally: _put(m, name, old)
    W = sum(c.width for c, _ in cells) + 30; H = max(c.height for c, _ in cells) + 28; S = Image.new('RGB', (W, H), (24, 24, 26)); d = ImageDraw.Draw(S); x = 10
    for c, lab in cells: S.paste(c, (x, 24)); d.text((x, 6), lab, fill=(255, 214, 120)); x += c.width + 10
    out = a.out or os.path.join(os.environ.get('TEMP', '.'), f'lab_ab_{a.game}_s{a.seed}.png'); S.save(out); print('->', out, S.size)

def cmd_sweep(a):
    import new8
    keys = a.keys.split(',') if a.keys else list(new8.GAMES); errs = []; tot = 0.; n = 0
    for sd in [int(x) for x in a.seeds.split(',')]:
        for k in keys:
            t = time.time()
            try: im, fam = render_one(k, sd, {}); dt = time.time() - t; tot += dt; n += 1; print(f'{k:22s} s{sd:<4d} {fam:12s} {dt:5.1f}s', flush=True)
            except Exception as e: errs.append((k, sd, repr(e))); print(f'{k:22s} s{sd:<4d} ERROR {e!r}', flush=True)
    print(f'{n} covers, mean {tot / max(n, 1):.1f}s;  ERRORS {errs}'); sys.exit(1 if errs else 0)

def cmd_parity(a):
    sys.exit(subprocess.call([sys.executable, os.path.join(SC, 'rebaseline.py')] + ([] if a.save else ['--check'])))

def cmd_consts(a):
    import importlib, re
    for short, mn in MODS.items():
        m = importlib.import_module(mn)
        for n in sorted(x for x in dir(m) if x.isupper() and not x.startswith('_') and isinstance(getattr(m, x), (int, float, bool, str)) and not isinstance(getattr(m, x), type)):
            if not a.filter or re.search(a.filter, n, re.I): print(f'{short}.{n} = {getattr(m, n)!r}')

def cmd_docs(a):
    """the generated docs: engine_map (ENGINE-MAP, PIPELINE section A, the style table) + the variable registry"""
    r = subprocess.call([sys.executable, os.path.join(HERE, 'engine_map.py')] + (['--check'] if a.check else []))
    if not a.check: r |= subprocess.call([sys.executable, os.path.join(SC, 'make_variable_registry.py')])
    sys.exit(r)

TOOL_GROUPS = [('parity / checks', lambda n: n in ('rebaseline', 'stress_sheet', 'family_sweep', 'exe_parity', 'lintrun', 'lintview', 'dump_meta_parity') or n.endswith('_audit')),
               ('doc / asset generators', lambda n: n.startswith(('make_', 'build_glyphs')) or n in ('svg_mark', 'sgdb_catalog')),
               ('review sheets (look at covers)', lambda n: n.endswith('_sheet') or n in ('preview', 'gallery', 'ref_view', 'title_zoom', 'decal_close', 'corpus', 'artscan')),
               ('experiments / A-B', lambda n: n.endswith(('_ab', '_lab', '_regress')) or n in ('lprof',)),
               ('product + libraries (imported by the engine, the sidecar or the tools)', lambda n: True)]

def cmd_tools(a):
    import ast, glob, re
    seen = {}
    for p in sorted(glob.glob(os.path.join(SC, '*.py'))):
        n = os.path.basename(p)[:-3]
        try: doc = (ast.get_docstring(ast.parse(open(p, encoding='utf-8').read())) or '').strip().split('\n')[0]
        except SyntaxError: doc = '?'
        if a.filter and not re.search(a.filter, n + ' ' + doc, re.I): continue
        seen.setdefault(next(g for g, f in TOOL_GROUPS if f(n)), []).append((n, doc))
    for g, _ in TOOL_GROUPS:
        if g in seen: print(f'\n{g}:'); [print(f'  {n:<22} {d[:130]}') for n, d in seen[g]]
    dev_ = []
    for p in sorted(glob.glob(os.path.join(HERE, '*.py'))):                    # Scipts/dev: the art-director review tools (ad_ab, marks_census, ad_process_map ...)
        n = os.path.basename(p)[:-3]
        try: doc = (ast.get_docstring(ast.parse(open(p, encoding='utf-8').read())) or '').strip().split('\n')[0]
        except SyntaxError: doc = '?'
        if not a.filter or re.search(a.filter, n + ' ' + doc, re.I): dev_.append((n, doc))
    if dev_: print('\ndev tools (python Scipts/dev/<name>.py):'); [print(f'  {n:<22} {d[:130]}') for n, d in dev_]
    print('\nEngine modules: Docs/guides/ENGINE-MAP.md. Older one-off scripts: Scipts/dev/archive/.')

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest='cmd', required=True)
    def common(p, game=True):
        if game: p.add_argument('game')
        p.add_argument('--seed', type=int, default=0); p.add_argument('--style', nargs='*'); p.add_argument('--set', nargs='*'); p.add_argument('--crop'); p.add_argument('--zoom', type=float); p.add_argument('--out'); return p
    common(sub.add_parser('render')).set_defaults(f=cmd_render); common(sub.add_parser('why')).add_argument('--full', action='store_true', help='also print LAYOUT and FOCUS'); sub.choices['why'].set_defaults(f=cmd_why); common(sub.add_parser('ab')).set_defaults(f=cmd_ab)
    p = sub.add_parser('sweep'); p.add_argument('--seeds', default='7,19,41'); p.add_argument('--keys'); p.set_defaults(f=cmd_sweep)
    p = sub.add_parser('parity'); p.add_argument('--save', action='store_true'); p.set_defaults(f=cmd_parity)
    p = sub.add_parser('consts'); p.add_argument('filter', nargs='?'); p.set_defaults(f=cmd_consts)
    p = sub.add_parser('docs'); p.add_argument('--check', action='store_true'); p.set_defaults(f=cmd_docs)
    p = sub.add_parser('tools'); p.add_argument('filter', nargs='?'); p.set_defaults(f=cmd_tools)
    a = ap.parse_args(); a.f(a)

if __name__ == '__main__': main()
