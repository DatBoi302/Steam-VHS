#!/usr/bin/env python3
"""Face-mark census (step 5 Phase B item 4): what the art director PLANS for each cover's face vs what actually PRINTS.

  python Scipts/dev/marks_census.py [--seeds 0,1] [--out Review/Item4_marks_census.png]

Renders the 50 ref55 games x seeds as the code is today (no change, no rebaseline), reads the print registry
(constraints.PRINT: every mark placed on the face) and the AD's plan (Style.labels = labels + glyphs + stickers),
prints the numbers (planned / printed per cover, by profile, by family, per mark) and writes a sheet: one row per
printed-mark count, six covers each, each captioned with what is on it and what was planned but did not print
(no free corner, or the family already prints that item itself, e.g. a studio line). Raw rows: <out>.json."""
import os, sys, json, argparse, collections, random, io
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.normpath(os.path.join(HERE, '..')); ROOT = os.path.normpath(os.path.join(SC, '..'))
if SC not in sys.path: sys.path.insert(0, SC)
NAME = {'rating box': 'rating', 'score stamp': 'score', 'studio mark': 'studio', 'rental sticker': 'rental', 'ribbon': 'new', 'label box': 'store label'}
SKIP = {'text', 'title', 'logo', 'cutout', 'picture', 'art', 'plate'}


def printed(row): return [NAME.get(k, k.replace('extra ', '')) for k in row['face']]


def missing(row):
    p = set(printed(row)); return [l for l in row['labels'] if l not in p and not (l == 'new' and 'burst' in p)]


def collect(seeds):
    os.chdir(SC); import vhs_engine as v, ref55, constraints as CN
    from engine.state import LAYOUT
    idx = json.load(open(os.path.join(ref55.R55, 'index.json'))); rows = []
    for o in seeds:
        for k in sorted(idx):
            meta, cap, assets = ref55.load(k, idx[k]); seed = idx[k]['appid'] + o
            st = v.art_direct(cap, meta, seed, assets); im = v.render(cap, meta, seed, st, assets).convert('RGB')
            face = [it.kind for it in CN.PRINT.items if it.panel == 'face' and it.kind not in SKIP and not ({'title', 'logo', 'baked_title', 'flush', 'bleed'} & set(it.tags))]      # flush / bleed = the family's own card (frostlabel's frosted panel, sunset's stripes, collector's thumb plate), not a mark
            b = io.BytesIO(); im.resize((im.width // 3, im.height // 3)).save(b, 'JPEG', quality=88)
            rows.append(dict(game=k, off=o, family=LAYOUT.get('family') or st.family, profile=st.profile, labels=list(st.labels), face=face, jpg=b.getvalue().hex()))
            print(f'{k} +{o}: planned {len(st.labels)} printed {len(face)}', flush=True)
    return rows


def report(rows):
    n = len(rows); P = [len(printed(r)) for r in rows]; L = [len(r['labels']) for r in rows]
    print(f'\n{n} covers: planned {sum(L) / n:.2f} marks per cover, printed {sum(P) / n:.2f}')
    print('printed per cover:', ', '.join(f'{k}: {v * 100 // n} %' for k, v in sorted(collections.Counter(P).items())))
    by = collections.defaultdict(list)
    for r, a, b in zip(rows, L, P): by[r['profile']].append((a, b))
    print('by profile (planned / printed):', ', '.join(f'{p} {sum(a for a, _ in v) / len(v):.1f} / {sum(b for _, b in v) / len(v):.1f}' for p, v in by.items()))
    plan, hit = collections.Counter(), collections.Counter()
    for r in rows:
        p = set(printed(r))
        for l in r['labels']: plan[l] += 1; hit[l] += l in p or (l == 'new' and 'burst' in p)
    print('per mark, planned -> printed:', ', '.join(f'{l} {c}->{hit[l]}' for l, c in plan.most_common()))


def sheet(rows, out, cols=6, W=200):
    from PIL import Image, ImageDraw, ImageFont
    groups = collections.defaultdict(list)
    for r in rows: groups[min(len(printed(r)), 5)].append(r)
    rnd = random.Random(7); font = ImageFont.truetype('arial.ttf', 12); fontb = ImageFont.truetype('arialbd.ttf', 15); cells = []
    for k in sorted(groups):
        xs = groups[k][:]; rnd.shuffle(xs); xs.sort(key=lambda r: r['profile']); seen, pick = set(), []
        for r in xs:                                                                   # one per wear profile first, then any
            if r['profile'] not in seen: seen.add(r['profile']); pick.append(r)
        pick += [r for r in xs if r not in pick]; cells.append((k, pick[:cols], len(groups[k])))
    th = lambda r: Image.open(io.BytesIO(bytes.fromhex(r['jpg'])))
    t0 = th(rows[0]); TH = int(t0.height * W / t0.width); H = TH + 64
    img = Image.new('RGB', (cols * (W + 10) + 10, len(cells) * (H + 34) + 10), (36, 36, 36)); d = ImageDraw.Draw(img)
    for i, (k, pick, tot) in enumerate(cells):
        y = 10 + i * (H + 34)
        d.text((10, y), f"{k}{'+' if k == 5 else ''} mark{'s' if k != 1 else ''} printed on the face  ({tot} of {len(rows)} covers = {100 * tot // len(rows)} %)", fill=(255, 230, 140), font=fontb)
        for j, r in enumerate(pick):
            x = 10 + j * (W + 10); img.paste(th(r).resize((W, TH)), (x, y + 24))
            t = [f"{r['game'][:20]} +{r['off']}", f"{r['family']} / {r['profile']}", 'on it: ' + ', '.join(printed(r))[:30], 'planned, not printed: ' + (', '.join(missing(r)) or '-')[:18]]
            for m, s in enumerate(t): d.text((x, y + 26 + TH + m * 14), s, fill=(235, 235, 235) if m < 3 else (255, 160, 160), font=font)
    img.save(out); print(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--seeds', default='0,1'); ap.add_argument('--out', default=os.path.join(ROOT, 'Review', 'Item4_marks_census.png'))
    ap.add_argument('--from-json', action='store_true', help='skip the renders: redraw the sheet / numbers from <out>.json'); a = ap.parse_args()
    out = os.path.abspath(a.out); js = os.path.splitext(out)[0] + '.json'
    rows = json.load(open(js)) if a.from_json else collect([int(s) for s in a.seeds.split(',')])
    if not a.from_json: json.dump(rows, open(js, 'w'))
    report(rows); sheet(rows, out)


if __name__ == '__main__': main()
