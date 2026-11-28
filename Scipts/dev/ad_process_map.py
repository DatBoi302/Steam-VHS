#!/usr/bin/env python3
"""The art director's process map, generated from the code (step 5 deliverable): Docs/guides/AD-PROCESS-MAP.svg

  python Scipts/dev/ad_process_map.py [--seeds 0,1,2,3] [--render-seeds 0] [--out Docs/guides/AD-PROCESS-MAP.svg]

Where each part comes from (nothing on the map is typed by hand):
  - the choices and their order: every decide() call in art_direct and in the render stages (dev/engine_map.py ad_choices /
    render_choices, the same parse that writes AD-MAP.md); the phase headings are art_direct's own '# N ...' step comments
  - dice vs content-aware: each call's `reads=` (and the rules' `reads`): a choice that reads a measured factor or Steam data
    is content-aware, one that reads only an earlier choice follows it, one with no reads is pure dice; hard rules from Rule.hard
  - the measured factors: ArtworkProfile's properties (first docstring line)
  - the outcome shares: art_direct run over the 50 ref55 games x --seeds (render-time choices: rendered x --render-seeds)
Re-run after a Phase B change; the shares then show what the change did. No engine state changes; nothing is rebaselined."""
import os, sys, ast, json, argparse, collections, html
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.normpath(os.path.join(HERE, '..')); ROOT = os.path.normpath(os.path.join(SC, '..'))
for p_ in (SC, HERE):
    if p_ not in sys.path: sys.path.insert(0, p_)

CHOICE = ('profile', 'family', 'wear')                    # reads that are earlier choices, not measurements
COL = {'dice': ('#E8EEF6', '#5B7290'), 'content': ('#FCEBD2', '#B7741B'), 'follows': ('#E0F2EE', '#2F8A78'), 'fixed': ('#F1F0EC', '#8A867C'), 'hard': ('#FBE3E1', '#B23A30')}
LEGEND = (('dice', 'dice: fixed odds, its own named dice'), ('content', 'content-aware: reads a measured factor or Steam data'),
          ('follows', 'follows an earlier choice (profile / family)'), ('fixed', 'fixed: recorded, no dice (pin, lock, log)'), ('hard', "hard rule: holds under every policy (the owner's rules)"))


def classify(c, factors):
    rd = [x.strip() for x in (c.get('reads') or '').split(',') if x.strip()]
    if 'hard rule' in (c.get('why') or '') or c.get('hard'): return 'hard'
    if any(x in factors or x.startswith('steam') or x in ('picture flatness', 'per label') or x.startswith('(per label') for x in rd): return 'content'
    if rd and all(x in CHOICE for x in rd): return 'follows'
    return 'fixed' if c['kind'] == 'note' else 'dice'


def phases():
    """[(line, heading)] from art_direct's '# N ...' step comments"""
    import engine.ad as AD
    out = []
    for i, l in enumerate(open(AD.__file__, encoding='utf-8').read().split('\n'), 1):
        s = l.strip()
        if s.startswith('# ') and s[2:3].isdigit() and l.startswith('    #'): out.append((i, s[2:]))
    return out


def sample(seeds, render_seeds):
    """{choice: Counter(result)} over ref55 x seeds (art_direct), + render-time choices over ref55 x render_seeds; factor stats"""
    os.chdir(SC); import vhs_engine as v, ref55
    from engine.state import AD_LOG
    idx = json.load(open(os.path.join(ref55.R55, 'index.json'))); res = collections.defaultdict(collections.Counter); fac = collections.defaultdict(list); n = 0
    def norm(x): return x if isinstance(x, (str, bool, int)) or x is None else (round(x, 1) if isinstance(x, float) else str(x))
    for o in sorted(set(seeds) | set(render_seeds)):
        for k in sorted(idx):
            meta, cap, assets = ref55.load(k, idx[k]); seed = idx[k]['appid'] + o; st = v.art_direct(cap, meta, seed, assets)
            if o in seeds:
                n += 1
                for e in AD_LOG:
                    if 'result' in e: res[('ad', e['choice'])][norm(e['result'])] += 1
                    if e['choice'] == 'measured' and o == seeds[0]:
                        for f_, x in e.items():
                            if f_ not in ('choice', 'kind', 'why', 'reads', 'at'): fac[f_].append(x)
            if o in render_seeds:
                v.render(cap, meta, seed, st, assets)
                for e in AD_LOG:
                    if e.get('at') == 'render' and 'result' in e and e['kind'] != 'fixed' and not isinstance(e['result'], (list, tuple)): res[('render', e['choice'])][norm(e['result'])] += 1
    return res, fac, n


def share(cnt, top=4):
    tot = sum(cnt.values())
    if not tot: return ''
    if set(cnt) <= {True, False}: return f'yes {100 * cnt[True] / tot:.0f} % of the times it is asked'
    if all(isinstance(k, float) for k in cnt): ks = sorted(cnt.elements()); return f'{ks[0]:g} .. {ks[-1]:g}, median {ks[len(ks) // 2]:g}'
    items = cnt.most_common(); s = ' · '.join(f'{k} {100 * c / tot:.0f} %' for k, c in items[:top])
    return s + (f' · +{len(items) - top} more' if len(items) > top else '')


def esc(s): return html.escape(str(s), quote=True)


def cut(s, n):
    """s cut at a word boundary to at most n characters (an ellipsis when cut)"""
    return s if len(s) <= n else s[:n].rsplit(' ', 1)[0] + ' …'


def wrap(s, n):
    out, line = [], ''
    for w in str(s).split():
        if len(line) + len(w) + 1 > n and line: out.append(line); line = w
        else: line = (line + ' ' + w).strip()
    return out + ([line] if line else [])


def build(res, fac, n_ad, seeds, render_seeds):
    import engine_map as EM, engine.ad as AD
    from engine.ad_factors import ArtworkProfile
    from functools import cached_property
    factors = {k: (a.func.__doc__ or '').strip().split('\n')[0] for k, a in vars(ArtworkProfile).items() if isinstance(a, cached_property)}
    factors['have_logo'] = 'a logo asset was supplied'
    hard_reads = {x.strip() for r in AD.FAMILY_RULES if r.hard for x in r.reads.split(',')}
    W = 1040; X0, NW = 24, 470; TX = X0 + NW + 18; y = 0; parts = []
    def T(x, y_, s, size=12, weight='normal', fill='#2B2A27', anchor='start', italic=False):
        parts.append(f'<text x="{x}" y="{y_}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}"{" font-style=\"italic\"" if italic else ""}>{esc(s)}</text>')
    def box(x, y_, w, h, kind, dash=False):
        f, s = COL[kind]; parts.append(f'<rect x="{x}" y="{y_}" width="{w}" height="{h}" rx="7" fill="{f}" stroke="{s}" stroke-width="{2 if kind == "hard" else 1.2}"{" stroke-dasharray=\"5 4\"" if dash else ""}/>')
    y = 34; T(X0, y, "The art director: how one cover is decided", 22, 'bold')
    y += 22; T(X0, y, f"Generated from the code by Scipts/dev/ad_process_map.py. Shares measured on the 50 reference games x {len(seeds)} seeds ({n_ad} covers); render-time shares on x {len(render_seeds)} seed(s).", 11.5, fill='#6B675F')
    # legend
    y += 18; lx = X0
    for k, s in LEGEND:
        box(lx, y, 14, 14, k, dash=(k == 'fixed')); T(lx + 20, y + 11.5, s, 11); lx += 20 + len(s) * 5.9 + 18
        if lx > W - 220: lx = X0; y += 22
    y += 34
    # phase 0: measure
    T(X0, y, '0 · Measure the artwork (once, lazily: a factor is computed only if a choice asks for it)', 15, 'bold'); y += 16
    T(X0, y, 'red = read by a hard rule; the share is over the covers where the factor was needed', 10.5, fill='#6B675F', italic=True); y += 10
    fx = X0; fy = y; cw = 245
    for i, (k, doc) in enumerate(sorted(factors.items())):
        if k in ('title_frame', 'plan'): continue
        vals = fac.get(k, []); st = ''
        if vals and all(isinstance(x, bool) for x in vals): st = f'true on {100 * sum(vals) / len(vals):.0f} %'
        elif vals and all(isinstance(x, (int, float)) for x in vals): st = f'{min(vals):.2f} .. {max(vals):.2f}' if any(isinstance(x, float) for x in vals) else f'{min(vals)} .. {max(vals)}'
        elif vals: st = f'set on {100 * sum(1 for x in vals if x) / len(vals):.0f} %'
        kind = 'hard' if k in hard_reads else 'content'
        box(fx, fy, cw - 8, 44, kind); T(fx + 8, fy + 16, k, 12, 'bold'); T(fx + cw - 16, fy + 16, st, 10.5, fill='#6B675F', anchor='end')
        T(fx + 8, fy + 33, (doc[:44] + '…') if len(doc) > 45 else doc, 10)
        fx += cw
        if fx + cw > W: fx = X0; fy += 52
    y = fy + 52 + 26
    # phases from art_direct
    ph = phases(); ad = EM.ad_choices()
    for c in ad: c['hard'] = 'hard rule' in c['why']
    def section(line): return max((p for p in ph if p[0] < line), default=(0, ''))[1]
    cur = None; prev_bottom = None
    T(X0, y, 'art_direct: decides the Style, in this order (before anything is drawn)', 15, 'bold'); y += 16
    for c in ad:
        sec = section(c['line'])
        if sec != cur:
            cur = sec; y += 10; T(X0, y + 4, cut(sec, 110), 12.5, 'bold', '#4A463F'); y += 14
        kind = classify(c, factors); rd = c['reads']
        if c['name'] == 'label (each)': rd = ', '.join(dict.fromkeys(x.strip() for *_, w_, p_ in AD.LABEL_ODDS for x in AD._label_reads(w_, p_).split(',') if x.strip()))
        lines = [f"{c['n']} · {c['name']}", EM.KIND[c['kind']] + (' × FAMILY_RULES' if c['rules'] else '') + (f"   dice {c['dice']}" if c['dice'] else '')]
        if rd: lines += [('reads: ' if i == 0 else '            ') + x for i, x in enumerate(wrap(rd, 70))][:2]
        h = 14 + 15 * len(lines); box(X0, y, NW, h, kind, dash=(kind == 'fixed'))
        for i, s in enumerate(lines): T(X0 + 10, y + 16 + 15 * i, s, 12.5 if i == 0 else 10.5, 'bold' if i == 0 else 'normal', '#2B2A27' if i < 2 else '#6B4A12')
        sh = share(res.get(('ad', c['name']), collections.Counter())) if not c['name'].endswith('(each)') else ''
        if c['name'] == 'label (each)':
            lab = {l: res.get(('ad', 'label ' + l), collections.Counter()) for l, *_ in AD.LABEL_ODDS}
            sh = ' · '.join(f"{l} {100 * cn[True] / max(1, sum(cn.values())):.0f} %" for l, cn in lab.items() if sum(cn.values()))
        why = wrap(c['why'], 74)[:2]; ty = y + 16
        for s in why: T(TX, ty, s, 10.5, fill='#4A463F'); ty += 14
        if not sh and c['kind'] != 'note': sh = 'not asked on the reference set (only with a user pool / preset band)'
        for s in wrap(sh, 74)[:2]: T(TX, ty, s, 10.5, 'bold', '#1F5F8B'); ty += 14
        if prev_bottom is not None: parts.append(f'<line x1="{X0 + 18}" y1="{prev_bottom}" x2="{X0 + 18}" y2="{y}" stroke="#B9B4AA" stroke-width="1.2"/>')
        prev_bottom = y + h; y += max(h, ty - y) + 8
    # hand-off
    y += 6; box(X0, y, NW, 30, 'fixed'); T(X0 + 10, y + 19, 'Style  →  render()   (the plugin may pin any field first: pins win, hard rules still hold)', 11.5, 'bold'); y += 52
    T(X0, y, 'render(): choices made while printing (they see the picture as printed)', 15, 'bold'); y += 16
    seen = collections.OrderedDict()
    for c in EM.render_choices(): seen.setdefault(c['name'], []).append(c)
    for name, cs in seen.items():
        c = next((x for x in cs if x['kind'] != 'note' and x['reads']), None) or next((x for x in cs if x['kind'] != 'note'), None) or max(cs, key=lambda x: len(x['why'])); c = dict(c, hard=any('hard rule' in x['why'] for x in cs))
        kind = classify(c, factors); lines = [name, EM.KIND[c['kind']] + (f'   {len(cs) - 1} fixed outcome(s) besides' if len(cs) > 1 else '')]
        if c['reads']: lines.append('reads: ' + c['reads'])
        if c['hard']: lines.append(cut('hard rule: ' + next(x['why'] for x in cs if 'hard rule' in x['why'])[11:], 72))
        h = 14 + 15 * len(lines); box(X0, y, NW, h, kind)
        for i, s in enumerate(lines): T(X0 + 10, y + 16 + 15 * i, s, 12.5 if i == 0 else 10.5, 'bold' if i == 0 else 'normal', '#2B2A27' if i < 2 else '#6B4A12')
        ty = y + 16
        for s in wrap(c['why'], 74)[:2]: T(TX, ty, s, 10.5, fill='#4A463F'); ty += 14
        sh = share(res.get(('render', name), collections.Counter())) or ('never happened on the reference set' if c['kind'] != 'note' else '')
        for s in wrap(sh, 74)[:2]: T(TX, ty, s, 10.5, 'bold', '#1F5F8B'); ty += 14
        y += max(h, ty - y) + 8
    y += 20; T(X0, y, 'Blue numbers = what actually came out on the reference set. A choice that is never asked on it (a preset band, a user pool) shows none.', 10.5, fill='#6B675F', italic=True)
    H = y + 24
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Segoe UI, Helvetica, Arial, sans-serif">'
            f'<rect width="{W}" height="{H}" fill="#FBFAF7"/>' + ''.join(parts) + '</svg>')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--seeds', default='0,1,2,3'); ap.add_argument('--render-seeds', default='0')
    ap.add_argument('--out', default=os.path.join(ROOT, 'Docs', 'guides', 'AD-PROCESS-MAP.svg')); a = ap.parse_args()
    out = os.path.abspath(a.out); seeds = [int(s) for s in a.seeds.split(',') if s.strip()]; rs = [int(s) for s in a.render_seeds.split(',') if s.strip()]
    res, fac, n = sample(seeds, rs); svg = build(res, fac, n, seeds, rs)
    open(out, 'w', encoding='utf-8').write(svg); print(out, f'{len(svg) // 1024} KB')


if __name__ == '__main__': main()
