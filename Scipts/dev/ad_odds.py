"""How often the art director picks each option: art_direct over the 50 ref55 games (real Steam data + logos) x seeds x pools.
Proves a dice change kept the ODDS (only the individual rolls move), and is the base for tuning the odds with the owner.
  python Scipts/dev/ad_odds.py save  out.json [--seeds 40]        sample and save the frequencies
  python Scipts/dev/ad_odds.py compare old.json new.json [--md out.md]   side by side; '!' = differs by more than 3 sampling sigmas
  python Scipts/dev/ad_odds.py pins [--seeds 20]                  how often pinning ONE field moves another field (should be 0)"""
import os, sys, json, math, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.normpath(os.path.join(HERE, '..')); sys.path.insert(0, SC)
POOLS = {'none': {}, 'pristine': {'band': 'pristine'}, 'average': {'band': 'average'}, 'poor': {'band': 'poor'}}
FIELDS = ('family', 'profile', 'wear', 'spine', 'frame', 'labels', 'busy', 'ground', 'cutout', 'logo_title')
PIN_TESTS = {'family': {'families': ['noir']}, 'profile': {'profiles': ['sealed']}, 'frame': {'frames': ['cream']}, 'wear': {'wear': [1.0, 1.0]},
             'labels': {'labels': ['rating']}, 'busy': {'busy': .5}}


def games():
    import ref55
    idx = json.load(open(os.path.join(ref55.R55, 'index.json')))
    for k in sorted(idx):
        meta, cap, assets = ref55.load(k, idx[k]); yield k, idx[k]['appid'], cap, meta, assets


def facts(st):
    """the Style as countable facts: one (field, value) per option, numbers bucketed"""
    out = [('family', st.family), ('profile', st.profile), ('wear', f'{math.floor(st.wear / .25) * .25:.2f}'), ('spine', st.spine), ('frame', st.frame),
           ('busy', f'{math.floor(st.busy / .2) * .2:.1f}'), ('ground', st.ground), ('cutout', st.cutout), ('logo_title', st.logo_title), ('n_labels', len(st.labels))]
    return out + [('label', l) for l in st.labels]


def cmd_save(a):
    import vhs_engine as v
    cnt = {p: {} for p in POOLS}; n = {p: 0 for p in POOLS}
    for k, appid, cap, meta, assets in games():
        for p, pool in POOLS.items():
            for s in range(a.seeds):
                st = v.art_direct(cap, meta, appid + s, assets, dict(pool)); n[p] += 1
                for f, x in facts(st): cnt[p].setdefault(f'{f}={x}', 0); cnt[p][f'{f}={x}'] += 1
    json.dump(dict(n=n, cnt=cnt), open(a.out, 'w'), indent=0, sort_keys=True); print('saved', a.out, n)


def cmd_compare(a):
    A, B = json.load(open(a.old)), json.load(open(a.new)); L = []; flagged = 0
    for p in POOLS:
        na, nb = A['n'][p], B['n'][p]; keys = sorted(set(A['cnt'][p]) | set(B['cnt'][p]))
        L += [f'\n### pool: {p}  ({na} covers before, {nb} after)', '', '| option | before | after | |', '|---|---|---|---|']
        for k in keys:
            pa, pb = A['cnt'][p].get(k, 0) / na, B['cnt'][p].get(k, 0) / nb
            sig = math.sqrt(max(pa * (1 - pa), 1e-9) / na + max(pb * (1 - pb), 1e-9) / nb); bad = abs(pa - pb) > 3 * sig and abs(pa - pb) > .01
            flagged += bad; L.append(f'| {k} | {pa:6.1%} | {pb:6.1%} | {"!" if bad else ""} |')
    txt = '\n'.join(L) + f'\n\n{flagged} options differ by more than 3 sampling sigmas (and over 1 point).\n'
    if a.md: open(a.md, 'w', encoding='utf-8').write(txt)
    print(txt if not a.md else txt.splitlines()[-1])


def cmd_pins(a):
    import vhs_engine as v
    moved = {f: {} for f in PIN_TESTS}; tot = 0
    for k, appid, cap, meta, assets in games():
        for s in range(a.seeds):
            base = v.art_direct(cap, meta, appid + s, assets); tot += 1
            for f, pool in PIN_TESTS.items():
                st = v.art_direct(cap, meta, appid + s, assets, dict(pool))
                for g in FIELDS:
                    if g != f and getattr(st, g) != getattr(base, g): moved[f][g] = moved[f].get(g, 0) + 1
    for f, m in moved.items(): print(f'pin {f:<8} moved: ' + (', '.join(f'{g} {c}/{tot}' for g, c in sorted(m.items())) or 'nothing'))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('save'); p.add_argument('out'); p.add_argument('--seeds', type=int, default=40); p.set_defaults(f=cmd_save)
    p = sub.add_parser('compare'); p.add_argument('old'); p.add_argument('new'); p.add_argument('--md'); p.set_defaults(f=cmd_compare)
    p = sub.add_parser('pins'); p.add_argument('--seeds', type=int, default=20); p.set_defaults(f=cmd_pins)
    a = ap.parse_args(); a.f(a)
