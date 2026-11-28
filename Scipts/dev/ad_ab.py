#!/usr/bin/env python3
"""Before / after review sheet for an art-director change (step 5 Phase B), with the reason printed under every pair.

  python Scipts/dev/ad_ab.py --before engine.PROFILE_ODDS='{"sealed": .12, "nearmint": .10, ...}' [--seeds 0,1,2] [--max 12] [--out Review/x.png]

'before' = the current code with the --before constants set (lab.py --set syntax, JSON values; several allowed); 'after' = the code as it is.
Runs the 50 ref55 games x seeds through art_direct both ways, keeps the covers where any AD choice changed, renders up to --max of them
(one per changed choice kind first), and labels each side with the PRINTED family + profile, and the AD choices that differ (from AD_LOG).
Prints the same list as text: the sheet's log. The owner's rule: say what changed and why on every cover (notes.md)."""
import os, sys, json, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.normpath(os.path.join(HERE, '..')); ROOT = os.path.normpath(os.path.join(SC, '..'))
if SC not in sys.path: sys.path.insert(0, SC)
if HERE not in sys.path: sys.path.insert(0, HERE)

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--before', nargs='+', required=True); ap.add_argument('--seeds', default='0,1,2'); ap.add_argument('--max', type=int, default=12)
    ap.add_argument('--out', default=os.path.join(ROOT, 'Review', 'AD_before_after.png')); a = ap.parse_args()
    a.out = os.path.abspath(a.out); os.chdir(SC); import lab, ref55, vhs_engine as v
    from engine.state import AD_LOG, LAYOUT
    from PIL import Image, ImageDraw, ImageFont
    idx = json.load(open(os.path.join(ref55.R55, 'index.json'))); games = {k: ref55.load(k, idx[k]) for k in sorted(idx)}
    after_vals = {}
    for spec in a.before:
        m, name, old = lab.set_tunable(spec); after_vals[spec] = (m, name, old)
    def mode(before):
        for spec, (m, name, old) in after_vals.items():
            lab._put(m, name, lab._val(spec.split('=', 1)[1]) if before else old)
    def ad(k, o):
        meta, cap, assets = games[k]; st = v.art_direct(cap, meta, idx[k]['appid'] + o, assets)
        return st, {e['choice']: e.get('result') for e in AD_LOG if 'result' in e}
    rows = []
    for o in [int(s) for s in a.seeds.split(',')]:
        for k in games:
            mode(True); sb, lb = ad(k, o); mode(False); sa, la = ad(k, o)
            diff = [(c, lb.get(c), la.get(c)) for c in dict.fromkeys(list(lb) + list(la)) if lb.get(c) != la.get(c)]
            if diff: rows.append((k, o, diff))
    print(f'{len(rows)} of {len(games) * len(a.seeds.split(","))} covers changed an AD choice')
    seen, pick = set(), []
    for r in rows:                                                       # one per changed choice kind first, then the rest
        kind = r[2][0][0]
        if kind not in seen: seen.add(kind); pick.append(r)
    pick += [r for r in rows if r not in pick]; pick = pick[:a.max]
    W = 300; font = ImageFont.truetype('arial.ttf', 14); cells = []
    for k, o, diff in pick:
        sides = []
        for before in (True, False):
            mode(before); meta, cap, assets = games[k]; st, _ = ad(k, o); im = v.render(cap, meta, idx[k]['appid'] + o, st, assets).convert('RGB')
            pr = LAYOUT.get('family') or st.family; lab_ = f'{pr} / {st.profile} {st.wear}' + ('' if pr == st.family else f' (picked {st.family}, printer swapped)')
            sides.append((im.resize((W, int(im.height * W / im.width))), lab_))
        r2 = lambda z: round(z, 2) if isinstance(z, float) else z; why = '; '.join(f'{c}: {r2(b)} -> {r2(x)}' for c, b, x in diff)[:150]
        cells.append((f'{len(cells) + 1}. {k[:24]} +{o}', sides, why)); print(f'{len(cells)}. {k} +{o}: {why}')
    mode(False)
    if not cells: return
    H = max(c[1][0][0].height for c in cells) + 62; cols = 3
    sheet = Image.new('RGB', (cols * (2 * W + 30), ((len(cells) + cols - 1) // cols) * (H + 20)), (40, 40, 40)); d = ImageDraw.Draw(sheet)
    for n, (t, ((b, lb), (af, la)), why) in enumerate(cells):
        x, y = (n % cols) * (2 * W + 30) + 10, (n // cols) * (H + 20) + 6
        d.text((x, y), t, fill=(255, 255, 255), font=font); sheet.paste(b, (x, y + 20)); sheet.paste(af, (x + W + 8, y + 20)); yy = y + 22 + b.height
        d.text((x, yy), 'before: ' + lb, fill=(255, 170, 170), font=font); d.text((x + W + 8, yy), 'after: ' + la, fill=(170, 255, 170), font=font)
        d.text((x, yy + 18), 'why: ' + why[:95], fill=(230, 230, 150), font=font)
    os.makedirs(os.path.dirname(a.out), exist_ok=True); sheet.save(a.out); print(a.out)

if __name__ == '__main__': main()
