#!/usr/bin/env python3
"""ARCHIVED 2026-11-24 (broken since the family odds moved; its proposal shipped; use dev/ad_odds.py and lab.py why). Family / style weight audit (art_direct only, no rendering, in-memory what-if for the proposal; never edits vhs_engine.py).
  python weights_audit.py                 24 corpus games x 300 seeds (seed = appid + k), baseline vs proposal, assets on/off
  python weights_audit.py --seeds 100     fewer seeds      --no-proposal   baseline only      --games 620 1091500   subset
Paths: tag = choose_family returned a tag family (hard override) | budget = busy-edges+logo rule kept budget | draw = weighted FAMILY_WEIGHTS draw.
The proposal is applied by rewriting the SOURCE TEXT of art_direct in a private namespace (see PROPOSAL / apply_proposal): the engine module itself is untouched."""
import os, sys, math, inspect, argparse, collections, random
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from PIL import Image
import bench, vhs_engine as v

# ------------------------------------------------------------------ the proposal (numbers are the whole patch; see Docs/research/WEIGHTS-AUDIT.md)
PROPOSAL = dict(
    weights={'collector': .14, 'rental': .09, 'colorspine': .09, 'noir': .07, 'sleeve': .09, 'paperprint': .08, 'overprint': .08, 'tsrposter': .08, 'memphis': .07, 'brandblock': .07, 'arcs': .07,
             'poster': .10, 'wrap': .09, 'ribbon': .09, 'bars': .07, 'grid80': .07, 'sunset': .08, 'budget': .08, 'retro': .08, 'euro': .06, 'kids': .04, 'horror': .04, 'obi': .04},   # sum 1.77 (was 1.78)
    noasset={'collector': .35, 'noir': .5, 'paperprint': .5},     # NEEDS_LOGO factor when no logo+hero (was .2 for all three)
    budget_keep=.15,      # choose_family's busy-edges budget rule keeps 'budget' this often (was .40)
    p_base=.20, p_slope=.25, p_max=.60,   # tag override fires with prob min(p_max, p_base + p_slope*score)  (was: always, once score >= .55)
    aff=3.0)              # a tag family's draw weight x (1 + aff*score) even when the override did not fire

def tag_scores(meta):
    tags = [t.lower() for t in (tuple(meta.all_tags) or tuple(meta.tags))][:10]
    return {f: sum(tb.get(t, 0) / (1 + .35 * i) for i, t in enumerate(tags)) for f, tb in v.FAMILY_TAGS.items()}

def choose_family_scored(art, st, plan, meta):
    """same decision as vhs_engine.choose_family but also returns every tag-family score (for the soft boost / probabilistic override)"""
    if st.family != 'auto': return st.family, {}
    sc = tag_scores(meta); best, bs = None, .55
    for f, s in sc.items():
        if s >= bs: best, bs = f, s
    if best: return best, sc
    if plan['et'] >= v.QUIET and plan['eb'] >= v.QUIET and v.find_logo(art): return 'budget', sc
    return 'poster', sc

def apply_proposal(P):
    """returns art_direct' compiled from art_direct's own source with 4 textual edits, in a private copy of the module namespace"""
    src = inspect.getsource(v.art_direct)
    edits = [("fam = choose_family(art, base, plan, meta)", "fam, SC = choose_family_scored(art, base, plan, meta)"),
             ("if fam == 'budget' and r.random() < .6: fam = 'poster'",
              "_AUDIT['path'] = 'tag' if fam not in ('poster', 'budget') else ('budget' if fam == 'budget' else 'draw')\n"
              "    if fam == 'budget' and r.random() >= BUDGET_KEEP: fam = 'poster'; _AUDIT['path'] = 'draw'\n"
              "    elif fam not in ('poster', 'budget') and r.random() >= min(P_MAX, P_BASE + P_SLOPE * SC.get(fam, 0)): fam = 'poster'; _AUDIT['path'] = 'draw'"),
             ("FAMILY_WEIGHTS.get(f, .05) *", "FAMILY_WEIGHTS.get(f, .05) * (1. + AFF * SC.get(f, 0)) *"),
             ("(1. if have else .2)", "(1. if have else NOASSET.get(f, .2))")]
    for a, b in edits:
        assert a in src, f'engine changed, edit target missing: {a}'; src = src.replace(a, b)
    ns = dict(v.__dict__); ns.update(FAMILY_WEIGHTS=P['weights'], NOASSET=P['noasset'], BUDGET_KEEP=P['budget_keep'], P_BASE=P['p_base'], P_SLOPE=P['p_slope'], P_MAX=P['p_max'], AFF=P['aff'],
                                    choose_family_scored=choose_family_scored, _AUDIT={})
    exec(compile(src, '<art_direct-proposed>', 'exec'), ns); return ns['art_direct'], ns['_AUDIT']

# ------------------------------------------------------------------ speed: memoise the two image analyses (pure functions of the capsule)
def fp(a): return (a.size, tuple(a.getpixel((x, y)) for x in range(5, a.width, 47) for y in range(7, a.height, 61)))
def install_caches():
    orig = dict(plan_fit=v.plan_fit, find_logo=v.find_logo); c = collections.defaultdict(dict)
    def memo(tag, fn):
        def w(art, *a, **k):
            key = fp(art)
            if key not in c[tag]: c[tag][key] = fn(art, *a, **k)
            return c[tag][key]
        return w
    v.tune('plan_fit', memo('pf', orig['plan_fit'])); v.tune('find_logo', memo('fl', orig['find_logo']))
    return orig

def load_games(ids):
    return {i: bench.load(i) for i in ids}

def collect(ad, games, n, assets, hook=None):
    """-> list of dict(app, seed, fam, prof, frame, eff, labels, spine, path)"""
    out = []
    for i, (cap, meta) in games.items():
        cf = v.choose_family(cap.convert('RGB'), v.Style(), v.plan_fit(cap.convert('RGB'), v.Style()), meta)    # baseline decision (deterministic per game)
        for k in range(n):
            seed = i + k
            if hook: hook.clear()
            st = ad(cap, meta, seed, assets)
            if hook: path = hook['path']
            elif cf not in ('poster', 'budget'): path = 'tag'
            elif cf == 'budget': path = 'draw' if __import__('engine.dice', fromlist=['stream']).stream('ad.family', seed).random() >= .15 else 'budget'      # the AD's own first family roll (art_direct keeps budget 15 %)
            else: path = 'draw'
            out.append(dict(app=i, seed=seed, fam=st.family, prof=st.profile, frame=st.frame, eff=v.eff_frame(st), labels=st.labels, spine=st.spine, path=path))
    return out

# ------------------------------------------------------------------ metrics
def share(recs, key, fams=None):
    c = collections.Counter(key(r) for r in recs); n = len(recs) or 1
    return {k: c.get(k, 0) / n for k in (fams or c)}
def per_game(recs):
    g = collections.defaultdict(list)
    for r in recs: g[r['app']].append(r)
    out = {}
    for a, rs in g.items():
        p = share(rs, lambda r: r['fam']); top = max(p, key=p.get)
        out[a] = dict(top=top, tops=p[top], distinct=len(p), e10=sum(1 - (1 - q) ** 10 for q in p.values()), coll=sum(q * q for q in p.values()),
                      path=collections.Counter(r['path'] for r in rs).most_common(1)[0][0])
    return out
def entropy_n(p): return math.exp(-sum(q * math.log(q) for q in p.values() if q > 0))
def summary(recs, fams, lo=.015, hi=.12):
    p = share(recs, lambda r: r['fam'], fams); pg = per_game(recs); n = len(pg)
    return dict(tag=share(recs, lambda r: r['path']).get('tag', 0), budget=share(recs, lambda r: r['path']).get('budget', 0), draw=share(recs, lambda r: r['path']).get('draw', 0),
                max=max(p.items(), key=lambda kv: kv[1]), min=min(p.items(), key=lambda kv: kv[1]), effN=entropy_n(p), libp2=sum(q * q for q in p.values()), starved=[f for f in fams if p[f] < lo], dominant=[f for f in fams if p[f] > hi],
                gtop=sum(x['tops'] for x in pg.values()) / n, gdist=sum(x['distinct'] for x in pg.values()) / n, e10=sum(x['e10'] for x in pg.values()) / n, coll=sum(x['coll'] for x in pg.values()) / n,
                over40=[a for a, x in pg.items() if x['tops'] > .40])

def pct(x): return f'{100 * x:5.1f}'
def table(rows, head): 
    w = [max(len(str(r[i])) for r in [head] + rows) for i in range(len(head))]
    print('  '.join(str(h).ljust(w[i]) for i, h in enumerate(head))); print('  '.join('-' * x for x in w))
    for r in rows: print('  '.join(str(c).ljust(w[i]) for i, c in enumerate(r)))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--seeds', type=int, default=300); ap.add_argument('--games', nargs='*', type=int); ap.add_argument('--no-proposal', action='store_true'); a = ap.parse_args()
    import glob
    ids = sorted(int(os.path.splitext(os.path.basename(p))[0]) for p in glob.glob(os.path.join(bench.ROOT, 'capsules', '*.jpg')))
    if a.games: ids = [i for i in ids if i in a.games]
    orig = install_caches(); N = a.seeds
    try:
        games = load_games(ids); titles = {i: games[i][1].title for i in ids}; fams = sorted(v.BUILDERS, key=lambda f: -v.FAMILY_WEIGHTS[f])
        NOA = None; HAVE = {'logo': Image.new('RGBA', (240, 70), (255, 255, 255, 255)), 'hero': Image.new('RGB', (920, 430), (40, 40, 60))}
        runs = {'base/no-assets': collect(v.art_direct, games, N, NOA), 'base/assets': collect(v.art_direct, games, N, HAVE)}
        if not a.no_proposal:
            ad2, hook = apply_proposal(PROPOSAL); fam2 = sorted(PROPOSAL['weights'], key=lambda f: -PROPOSAL['weights'][f])
            runs['prop/no-assets'] = collect(ad2, games, N, NOA, hook); runs['prop/assets'] = collect(ad2, games, N, HAVE, hook)
        W = v.FAMILY_WEIGHTS; tot = sum(W.values()); print(f'{len(ids)} games x {N} seeds = {len(ids) * N} covers per run; sum(FAMILY_WEIGHTS)={tot:.2f}; engine untouched\n')

        # (a) family distribution
        print('== (a) FAMILY SHARE %  nominal = FAMILY_WEIGHTS/sum | eff.noassets = after NEEDS_LOGO x.2 | observed overall (tag+budget+draw) ==')
        nom_na = {f: W[f] * (.2 if f in v.NEEDS_LOGO else 1.) for f in W}; tna = sum(nom_na.values())
        sh = {k: share(r, lambda x: x['fam'], fams) for k, r in runs.items() if k.startswith('base')}
        dr = {k: share([x for x in r if x['path'] == 'draw'], lambda x: x['fam'], fams) for k, r in runs.items() if k.startswith('base')}
        tg = {k: share([x for x in r if x['path'] == 'tag'], lambda x: x['fam'], fams) for k, r in runs.items() if k.startswith('base')}
        rows = [[f, f'{W[f]:.2f}', pct(W[f] / tot), pct(nom_na[f] / tna), pct(sh['base/no-assets'][f]), pct(sh['base/assets'][f]), pct(dr['base/no-assets'][f]), pct(dr['base/assets'][f]), pct(tg['base/no-assets'][f]),
                 ('STARVED' if min(sh['base/no-assets'][f], sh['base/assets'][f]) < .015 else '') + ('DOMINANT(draw)' if max(dr['base/no-assets'][f], dr['base/assets'][f]) > .12 else '') + ('FORCED-HEAVY' if max(sh['base/no-assets'][f], sh['base/assets'][f]) > .12 else '')] for f in fams]
        table(rows, ['family', 'w', 'nominal', 'eff.noA', 'obs noA', 'obs A', 'drawonly noA', 'drawonly A', 'tag noA', 'flag'])
        bg = [i for i in ids if v.choose_family(games[i][0].convert('RGB'), v.Style(), v.plan_fit(games[i][0].convert('RGB'), v.Style()), games[i][1]) == 'budget']
        print('games where choose_family returns budget (busy edges + logo):', bg, '-> kept as budget in', sum(1 for x in runs['base/assets'] if x['path'] == 'budget'), 'of', len(bg) * N, 'covers (rest fall to the weighted draw)')
        for k in ('base/no-assets', 'base/assets'):
            pc = collections.Counter(x['path'] for x in runs[k]); n = len(runs[k]); print(f'path {k}: ' + ', '.join(f'{p}={pc[p]} ({100 * pc[p] / n:.1f}%)' for p in ('tag', 'budget', 'draw')))

        # (b) per game
        print('\n== (b) PER GAME (base/assets): top family & share, distinct families in 300 seeds, E[distinct in 10 re-rolls], P(two re-rolls equal) ==')
        pg = per_game(runs['base/assets']); pgn = per_game(runs['base/no-assets'])
        rows = [[i, titles[i][:20], pg[i]['path'], pg[i]['top'], pct(pg[i]['tops']), pct(pgn[i]['tops']), pg[i]['distinct'], f"{pg[i]['e10']:.1f}", f"{pg[i]['coll']:.2f}", '>40%' if pg[i]['tops'] > .4 or pgn[i]['tops'] > .4 else ''] for i in ids]
        table(rows, ['appid', 'title', 'main path', 'top family', 'top% A', 'top% noA', 'distinct', 'E[dist/10]', 'P(rep)', 'flag'])

        # (c) profile / frame / labels
        print('\n== (c) PROFILE / FRAME / LABELS (base/assets; the same draw runs with and without assets) ==')
        R = runs['base/assets']; n = len(R)
        for nm, key in (('profile', 'prof'), ('frame (raw draw)', 'frame'), ('frame (eff_frame, what is printed)', 'eff'), ('spine (poster only)', 'spine')):
            rs = [x for x in R if x['fam'] == 'poster'] if nm.startswith('spine') else R
            print(f'{nm:36s}', ', '.join(f'{k} {100 * q:.1f}%' for k, q in sorted(share(rs, lambda x: x[key]).items(), key=lambda kv: -kv[1])))
        lc = collections.Counter(l for x in R for l in x['labels']); nl = collections.Counter(len(x['labels']) for x in R)
        print(f"{'labels (share of covers carrying)':36s}", ', '.join(f'{k} {100 * c / n:.1f}%' for k, c in lc.most_common()))
        print(f"{'labels per cover':36s}", ', '.join(f'{k}: {100 * nl[k] / n:.1f}%' for k in sorted(nl)))
        eff_by_fam = collections.Counter((x['fam'], x['eff']) for x in R)
        cream_f = sorted({f for f in fams if eff_by_fam[(f, 'cream')] > 0 and eff_by_fam[(f, 'black')] == 0}); print('families whose frame is hard-fixed to cream by eff_frame:', ', '.join(cream_f))
        print('frame draw only matters for family poster (everything else is overridden by eff_frame): poster share', pct(sh['base/assets']['poster']), '%')

        # (d) assets vs none
        print('\n== (d) WITH vs WITHOUT logo+hero assets (observed %, base) ==')
        rows = [[f, pct(sh['base/no-assets'][f]), pct(sh['base/assets'][f]), f"{100 * (sh['base/assets'][f] - sh['base/no-assets'][f]):+.1f}"] for f in fams]; table(rows, ['family', 'no assets', 'assets', 'delta pp'])
        for k in ('base/no-assets', 'base/assets'):
            s = summary(runs[k], fams); print(f"{k}: starved(<1.5%)={s['starved']} dominant(>12%)={s['dominant']}")

        # proposal
        if not a.no_proposal:
            print('\n== PROPOSAL (in-memory rewrite of art_direct; weights below) ==')
            print({k: P for k, P in PROPOSAL.items() if k != 'weights'}); pw = PROPOSAL['weights']; print('weights', pw, 'sum', round(sum(pw.values()), 2))
            sh2 = {k: share(r, lambda x: x['fam'], fams) for k, r in runs.items() if k.startswith('prop')}
            rows = [[f, f"{W[f]:.2f}>{pw[f]:.2f}", pct(sh['base/no-assets'][f]), pct(sh2['prop/no-assets'][f]), pct(sh['base/assets'][f]), pct(sh2['prop/assets'][f]),
                     ('STARVED ' if min(sh2['prop/no-assets'][f], sh2['prop/assets'][f]) < .015 else '') + ('DOMINANT' if max(sh2['prop/no-assets'][f], sh2['prop/assets'][f]) > .12 else '')] for f in fams]
            table(rows, ['family', 'weight', 'base noA', 'prop noA', 'base A', 'prop A', 'flag'])
            d2 = {k: share([x for x in r if x['path'] == 'draw'], lambda x: x['fam'], fams) for k, r in runs.items() if k.startswith('prop')}
            print('draw-path only (games without a tag family), base A -> prop A, and tag-path share of covers:'); print('  ' + ', '.join(f"{f} {100 * dr['base/assets'][f]:.1f}>{100 * d2['prop/assets'][f]:.1f}" for f in fams))
            print('draw-path only WITHOUT assets, base -> prop:'); print('  ' + ', '.join(f"{f} {100 * dr['base/no-assets'][f]:.1f}>{100 * d2['prop/no-assets'][f]:.1f}" for f in fams))
            print('\n-- summary (A = with assets, noA = without) --')
            rows = []
            for k in runs:
                s = summary(runs[k], fams)
                rows.append([k, pct(s['tag']), pct(s['budget']), pct(s['draw']), f"{s['max'][0]} {pct(s['max'][1])}", f"{s['min'][0]} {pct(s['min'][1])}", f"{s['effN']:.1f}", f"{s['libp2']:.3f}", len(s['starved']), len(s['dominant']), pct(s['gtop']), f"{s['gdist']:.1f}", f"{s['e10']:.1f}", f"{s['coll']:.2f}", len(s['over40'])])
            table(rows, ['run', 'tag%', 'budg%', 'draw%', 'max family', 'min family', 'effN', 'libP(same)', '#starved', '#dom', 'game top%', 'distinct/300', 'E[dist/10]', 'P(repeat)', '#games>40%'])
            print('\n-- per game top family share, base vs proposal (assets) --')
            pg2 = per_game(runs['prop/assets']); rows = [[i, titles[i][:20], pg[i]['top'], pct(pg[i]['tops']), pg2[i]['top'], pct(pg2[i]['tops']), f"{pg[i]['e10']:.1f}", f"{pg2[i]['e10']:.1f}"] for i in ids]
            table(rows, ['appid', 'title', 'base top', 'base%', 'prop top', 'prop%', 'E[d10] base', 'E[d10] prop'])
            P2 = runs['prop/assets']; print('\nproposal profile', ', '.join(f'{k} {100 * q:.1f}%' for k, q in share(P2, lambda x: x['prof']).items()), '| eff frame', ', '.join(f'{k} {100 * q:.1f}%' for k, q in share(P2, lambda x: x['eff']).items()),
                  '| base eff frame', ', '.join(f'{k} {100 * q:.1f}%' for k, q in share(R, lambda x: x['eff']).items()))
    finally: v.tune('plan_fit', orig['plan_fit']); v.tune('find_logo', orig['find_logo'])

if __name__ == '__main__': main()
