"""Codebase pass step 4: split the monolith vhs_engine.py into Scipts/engine/ by moving whole top-level statements.

Works ONLY from the frozen copy dev/split/monolith.py, so every run regenerates every module from scratch (iterating on
the placement table costs nothing and never stacks edits). Code text is moved verbatim, comments travel with the
statement below them. The only text edits are listed in TEXT_EDITS / LAZY and asserted to apply exactly once.

  python Scipts/dev/split/split_engine.py           # analysis only: module sizes, import cycles, rule violations
  python Scipts/dev/split/split_engine.py --write   # write Scipts/engine/*.py + the facade Scipts/vhs_engine.py
"""
import ast, os, re, sys, symtable, collections, textwrap

HERE = os.path.dirname(os.path.abspath(__file__)); SCIPTS = os.path.normpath(os.path.join(HERE, '..', '..'))
MONO = os.path.join(HERE, 'monolith.py'); ENGINE = os.path.join(SCIPTS, 'engine'); FACADE = os.path.join(SCIPTS, 'vhs_engine.py')

# ---- placement: snapshot line ranges -> module (a statement goes where its first code line falls)
RANGES = [(1, 47, 'base'), (48, 340, 'focus'), (341, 395, 'spine'), (396, 403, 'parts'), (404, 484, 'style'), (485, 578, 'draw'),
          (579, 653, 'fit'), (654, 685, 'art_look'), (686, 780, 'spine'), (781, 986, 'art_look'), (987, 1386, 'parts'),
          (1387, 1504, 'labels'), (1505, 1603, 'film'), (1604, 1683, 'labels'), (1684, 1784, 'parts'), (1785, 1809, 'fit'),
          (1810, 3460, 'parts'), (3461, 3527, 'subject'), (3528, 3860, 'parts'), (3861, 3861, 'families'), (3862, 3878, 'ad'),
          (3879, 3982, 'cutout'), (3983, 4056, 'spine'), (4057, 4126, 'parts'), (4127, 4135, 'families'), (4136, 4245, 'wear'),
          (4246, 4277, 'labels'), (4278, 4284, 'family_tables'), (4285, 4335, 'title_erase'), (4336, 4376, 'subject'),
          (4377, 4520, 'pipeline'), (4521, 4576, 'schema'), (4577, 4678, 'ad')]
AUTO_PRIVATE = [(987, 1386), (1684, 1784), (1810, 3460), (3528, 3860), (4057, 4126)]   # shared-helper ranges: a helper only ONE family uses moves into that family's file
NAME = {'place_extras': 'labels', 'wide_art': 'parts', 'is_wide': 'parts', 'fit_extend_raw': 'parts', 'fit_extend': 'parts',
        'mark_mask': 'focus', 'grim_level': 'ad_factors', 'tone_mult': 'ad_factors', 'GRIM_TAGS': 'ad_factors', 'hsv_to_rgb': 'draw', 'hue_stats': 'draw', 'mask_to_window': 'draw', 'subject_edges': 'draw'}                                                            # explicit overrides (name -> module)
FAMILY_OF = {'build_grid80_full': 'grid80', 'build_sunset_full': 'sunset'}                    # builder variants that live with their family
KEEP_IN_FACADE = {'__main__'}                                                                # the CLI block stays in vhs_engine.py
TOGETHER = [{'FX_PLATE', 'lockup_extras', 'build_collector'}]                                # build_collector rebinds FX_PLATE through globals(): one module
GLOBALS_OK = {'lockup_extras', 'build_collector'}                                            # the only functions allowed to use globals()
LAZY = {'_subject_redraw': ['BUILDERS']}                                                     # call-time import inside the function (the registry sits above the families)
TEXT_EDITS = {'base': [('os.path.dirname(os.path.abspath(__file__))', 'os.path.dirname(os.path.dirname(os.path.abspath(__file__)))', 2)]}  # engine/base.py sits one folder down: same paths
DOCS = {
    'base': 'Imports, the guarded ImageDraw (every sleeve print goes through constraints), paths, fonts table, panel geometry, colours, top-level switches.',
    'focus': 'What a crop / sticker must not cut or cover: baked-title boxes, logo masks, faces, protect maps, lint, stamp() registration.',
    'spine': 'Spine: logo fix on the spine, spine contrast / match to the face, stock spine styles, platform + glyph marks, spine marks.',
    'style': 'Meta (game facts) and Style (every art-director choice) records, wear PROFILES.',
    'draw': 'Drawing helpers: fonts, noise, blur, luminance, spaced text, font fitting, palette.',
    'fit': 'Fit solver: letterbox removal, crop, plan_fit, art extension, wide art. Uniform scale, never warp.',
    'art_look': 'The printed-art look (ART_FX): engrave / screen / lines ramps, keep masks, ink_treat, treat_art.',
    'parts': 'Printed parts shared by several families: credits, taglines, chips, barcodes, codes, studio marks, hero windows, grounds.',
    'labels': 'Label library and the label pass: rating, ribbons, score stamps, stickers, slot placement, extras, rental sticker.',
    'film': 'Film / sun-fade finish: apply_film and the FADE_* tunables.',
    'subject': 'Cut-out subject: find, gate, loose subject, redraw to another family, logo cards.',
    'cutout': 'Cut-out geometry: notch archetypes, notch label, cut shadow, apply_cutout.',
    'wear': 'Height map / base damage: creases, folds, tears, corner wear.',
    'family_tables': 'Family tables derived from family_specs.FamilySpec (the legacy names kept for readers).',
    'title_erase': 'Baked-title erase: glyph-shaped hole, inpaint_baked (model fill with cache), crop_clear_title, trim_logo.',
    'pipeline': 'render(): the order of operations of one cover (see Docs/guides/PIPELINE.md).',
    'schema': 'STYLE_SCHEMA: every style field with its options (the machine-readable truth behind --options).',
    'ad_factors': 'Art-director factors read by families too: how grim the game is (grim_level) and the family tone multipliers (tone_mult).',
    'ad': 'The art director: family choice and art_direct() (every draw of a Style).',
    'families': 'Family registry: BUILDERS (name -> builder) and build_ink(), the dispatcher every render uses.',
}

def units_of(src):
    t = ast.parse(src); lines = src.split('\n'); body = t.body; units = []
    for n in body:
        if units and n.lineno <= units[-1]['end']: units[-1]['nodes'].append(n); units[-1]['end'] = max(units[-1]['end'], n.end_lineno); continue
        units.append(dict(nodes=[n], start=(units[-1]['end'] + 1) if units else 1, code=n.lineno, end=n.end_lineno))
    for u in units: u['text'] = '\n'.join(lines[u['start'] - 1:u['end']])
    return t, units, lines

def analyse(src, units):
    top = symtable.symtable(src, 'mono', 'exec'); tabs = collections.defaultdict(list)
    for c in top.get_children(): tabs[(c.get_name(), c.get_lineno())].append(c)
    def globs(tab):
        out = {s.get_name() for s in tab.get_symbols() if s.is_global()}
        for c in tab.get_children(): out |= globs(c)
        return out
    for u in units:
        d, ld, imp = set(), set(), False
        for n in u['nodes']:
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                imp = True; d |= {(a.asname or a.name).split('.')[0] for a in n.names}; continue
            if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
                d.add(n.name)
                lineno = n.decorator_list[0].lineno if n.decorator_list else n.lineno
                for tb in tabs.get((n.name, n.lineno), []) + tabs.get((n.name, lineno), []): ld |= globs(tb)
                outer = list(n.decorator_list) + (list(n.args.defaults) + [x for x in n.args.kw_defaults if x] if isinstance(n, ast.FunctionDef) else list(n.bases))
                if isinstance(n, ast.ClassDef): outer += [s for s in n.body if not isinstance(s, ast.FunctionDef)]
                for e in outer: ld |= {s.id for s in ast.walk(e) if isinstance(s, ast.Name) and isinstance(s.ctx, ast.Load)}
            else:
                d |= stores(n)
                ld |= {s.id for s in ast.walk(n) if isinstance(s, ast.Name) and isinstance(s.ctx, ast.Load)}
        u['defs'], u['loads'], u['import'] = d, ld - d if not imp else set(), imp
        u['name'] = next((n.name for n in u['nodes'] if isinstance(n, (ast.FunctionDef, ast.ClassDef))), sorted(d)[0] if d else '')
        u['main'] = any(isinstance(n, ast.If) and '__main__' in ast.unparse(n.test) for n in u['nodes'])
        u['doc'] = u['start'] == 1 and isinstance(u['nodes'][0], ast.Expr) and isinstance(u['nodes'][0].value, ast.Constant)
        u['globals_call'] = 'globals()' in u['text']

def stores(n):
    """names a module-level statement binds (comprehension variables do not leak in Python 3)"""
    if isinstance(n, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp, ast.Lambda)): return set()
    out = {n.id} if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) else set()
    for c in ast.iter_child_nodes(n): out |= stores(c)
    return out

def place(units):
    owner = {}
    for i, u in enumerate(units):
        for d in u['defs']: owner[d] = i                    # last binding wins (ImageDraw -> the guarded one)
    users = collections.defaultdict(set)
    for i, u in enumerate(units):
        for nm in u['loads']:
            if nm in owner and owner[nm] != i: users[owner[nm]].add(i)
    mod = {}
    for i, u in enumerate(units):
        if u['doc'] or u['main']: mod[i] = None; continue
        m = next((r[2] for r in RANGES if r[0] <= u['code'] <= r[1]), None)
        if u['name'].startswith('build_') and u['name'] != 'build_ink': m = 'families.' + FAMILY_OF.get(u['name'], u['name'][6:])
        if any(('FS.' in ast.unparse(n)) for n in u['nodes'] if isinstance(n, ast.Assign)): m = 'family_tables'
        m = NAME.get(u['name'], m); mod[i] = m
        first = next((j for j in range(i) if units[j]['defs'] & u['defs'] and not units[j]['import']), None)
        if first is not None and not u['main']: mod[i] = mod[first]     # a rebinding stays with the first binding (FAMILY_WEIGHTS)
    auto = lambda u: any(a <= u['code'] <= b for a, b in AUTO_PRIVATE) and not u['name'].startswith('build_') and u['name'] not in NAME
    for _ in range(50):
        changed = False
        for i, u in enumerate(units):
            if not auto(u) or not users[i]: continue
            fams = {mod[j] for j in users[i]}
            if len(fams) == 1 and (f := next(iter(fams))) and f.startswith('families.') and mod[i] != f: mod[i] = f; changed = True
        if not changed: break
    for grp in TOGETHER:
        ms = {mod[i] for i, u in enumerate(units) if u['defs'] & grp or u['name'] in grp}
        assert len(ms) == 1, ('TOGETHER broken', grp, ms)
    for i, u in enumerate(units):
        assert not u['globals_call'] or u['name'] in GLOBALS_OK, ('globals() in', u['name'])
    return mod, owner, users

def deps(units, mod, owner):
    """module -> {module: names it imports}; external import lines per module"""
    need = collections.defaultdict(lambda: collections.defaultdict(set))
    for i, u in enumerate(units):
        m = mod[i] if mod[i] is not None else '__facade__'
        if u['import'] and m != '__facade__': continue
        loads = set(u['loads'])
        for nm in LAZY.get(u['name'], []): loads.discard(nm)
        for nm in loads:
            if nm not in owner: continue
            j = owner[nm]; src_m = mod[j]
            if units[j]['import']: need[m][('import', j)].add(nm)
            elif src_m != m: need[m][src_m].add(nm)
    return need

def import_lines(units, j, names):
    out = []
    for n in units[j]['nodes']:
        if isinstance(n, ast.Import):
            al = [a for a in n.names if (a.asname or a.name).split('.')[0] in names]
            if al: out.append('import ' + ', '.join(a.name + (f' as {a.asname}' if a.asname else '') for a in al))
        elif isinstance(n, ast.ImportFrom):
            al = [a for a in n.names if (a.asname or a.name) in names]
            if al: out.append(f'from {"." * n.level}{n.module} import ' + ', '.join(a.name + (f' as {a.asname}' if a.asname else '') for a in al))
    return out

def topo(mods, need):
    order, seen, stack = [], set(), []
    def go(m):
        if m in seen: return
        if m in stack:
            cyc = stack[stack.index(m):] + [m]
            raise SystemExit('IMPORT CYCLE:\n' + '\n'.join(f'  {a} needs from {b}: {sorted(need[a][b])}' for a, b in zip(cyc, cyc[1:])))
        stack.append(m)
        for d in sorted(k for k in need[m] if isinstance(k, str)): go(d)
        stack.pop(); seen.add(m); order.append(m)
    for m in ['base'] + sorted(mods): go(m)      # base first: the original header runs before anything else, in its original order
    return order

def wrap_import(mod_path, names, ordered):
    names = list(dict.fromkeys(n for n in ordered if n in names))
    head = f'from {mod_path} import '
    body = textwrap.wrap(', '.join(names), 150, break_on_hyphens=False, break_long_words=False)
    return head + body[0] if len(body) == 1 else head + '(' + ('\n    '.join([''] + body)) + ')'

def main(write):
    src = open(MONO, encoding='utf-8').read(); t, units, lines = units_of(src); analyse(src, units)
    mod, owner, users = place(units); need = deps(units, mod, owner)
    mods = sorted({m for m in mod.values() if m})
    if '--edges' in sys.argv:       # every two-way module pair, with the names each way and who uses them
        nm_user = collections.defaultdict(set)
        for i, u in enumerate(units):
            for x in u['loads']: nm_user[(mod[i], x)].add(u['name'])
        for a in mods:
            for b in mods:
                if a < b and b in need[a] and a in need[b]:
                    print(f'{a} <-> {b}')
                    print(f'   {a} uses {b}:', {x: sorted(nm_user[(a, x)])[:4] for x in sorted(need[a][b])})
                    print(f'   {b} uses {a}:', {x: sorted(nm_user[(b, x)])[:4] for x in sorted(need[b][a])})
        return
    order = topo(mods, need)
    ordered_names = [d for u in units for d in sorted(u['defs'], key=lambda x: u['text'].find(x))]
    size = collections.Counter()
    for i, u in enumerate(units): size[mod[i] or '__facade__'] += u['text'].count('\n') + 1
    print('modules (import order):'); print('  ' + ' '.join(f'{m}({size[m]})' for m in order)); print('  facade keeps', size['__facade__'], 'lines')
    fams = [m for m in order if m.startswith('families.')]; print(' ', len(fams), 'family files')
    if not write: return
    files = {}
    for m in order:
        body = []
        ext = [l for k, v in sorted(need[m].items(), key=lambda kv: kv[0][1] if isinstance(kv[0], tuple) else 1e9) if isinstance(k, tuple) for l in import_lines(units, k[1], v)]
        intern = [wrap_import('engine.' + d, need[m][d], ordered_names) for d in order if d in need[m]]
        def unit_text(u):
            if u['name'] not in LAZY: return u['text']
            fn = next(n for n in u['nodes'] if isinstance(n, ast.FunctionDef)); b0 = fn.body[0]
            has_doc = isinstance(b0, ast.Expr) and isinstance(b0.value, ast.Constant) and isinstance(b0.value.value, str)
            at = (b0.end_lineno if has_doc else b0.lineno - 1) - u['start'] + 1          # after the docstring, else before the first body line
            ls = u['text'].split('\n')
            ls.insert(at, '    from engine.families import ' + ', '.join(LAZY[u['name']]) + '      # call-time import: the registry sits above every family module')
            return '\n'.join(ls)
        text = '\n'.join(unit_text(units[i]) for i in range(len(units)) if mod[i] == m).strip('\n')
        for old, new, cnt in TEXT_EDITS.get(m, []):
            assert text.count(old) == cnt, (m, old, text.count(old)); text = text.replace(old, new)
        doc = DOCS.get(m) or (f'Family "{m.split(".")[1]}": its builder and the helpers only it uses.' if m.startswith('families.') else m)
        hdr = f'"""{doc}\nMoved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""'
        body = [hdr] + ext + intern + ['', text, '']
        if m == 'base': body = [hdr] + [text, '']          # base runs the original header in its original order
        path = os.path.join(ENGINE, *m.split('.')) + '.py'
        if m == 'families': path = os.path.join(ENGINE, 'families', '__init__.py')
        files[path] = '\n'.join(body)
    # facade
    fac = [units[0]['text'], 'import os, sys', "sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))",
           '# Facade: every engine name, re-exported from Scipts/engine/ (where each lives: the module docstrings, Docs/guides/PIPELINE.md).',
           '# SET a tunable / switch / function only through tune(name, value): a plain vhs_engine.X = ... no longer reaches the module that reads X.',
           'from engine import tune']
    fac += [wrap_import('engine.' + m, {d for i, u in enumerate(units) if mod[i] == m for d in u['defs']}, ordered_names) for m in order]
    fext = [l for k, v in sorted((kv for kv in need['__facade__'].items() if isinstance(kv[0], tuple)), key=lambda kv: kv[0][1]) for l in import_lines(units, k[1], v)]
    fac += fext + [''] + [u['text'].strip('\n') for i, u in enumerate(units) if mod[i] is None and not u['doc']] + ['']
    files[FACADE] = '\n'.join(fac)
    os.makedirs(os.path.join(ENGINE, 'families'), exist_ok=True)
    for p, s in files.items():
        compile(s, p, 'exec'); open(p, 'w', encoding='utf-8', newline='').write(s)
    print('wrote', len(files), 'files')
    # line map: monolith line -> (engine file, line), by walking each module's units in order (text is verbatim)
    lmap = {}
    for m in order + ['__facade__']:
        path = FACADE if m == '__facade__' else (os.path.join(ENGINE, 'families', '__init__.py') if m == 'families' else os.path.join(ENGINE, *m.split('.')) + '.py')
        new = files[path].split('\n'); ptr = 0; rel = os.path.relpath(path, SCIPTS).replace(os.sep, '/')
        for i, u in enumerate(units):
            if (mod[i] or '__facade__') != m or u['doc']: continue
            for k, line in enumerate(u['text'].split('\n')):
                if not line.strip(): continue
                j = next((x for x in range(ptr, min(len(new), ptr + 40)) if new[x] == line), None)
                if j is not None: ptr = j + 1
                lmap[u['start'] + k] = (rel, (j if j is not None else ptr) + 1)
    import json; json.dump(lmap, open(os.path.join(HERE, 'linemap.json'), 'w'))
    print('line map:', len(lmap), 'monolith lines -> engine files')

if __name__ == '__main__': main('--write' in sys.argv)
