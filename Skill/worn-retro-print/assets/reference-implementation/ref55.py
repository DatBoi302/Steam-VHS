"""Render the 50 reference games with the engine and build side-by-side sheets (user's reference | ours).
usage: python ref55.py [--family collector] [--only Cairn Tunic ...] [--per-sheet 4] [--out DIR] [--seed-offset 0]"""
import os, sys, glob, json, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from PIL import Image, ImageDraw
import vhs_engine as v, steam_meta as sm, logo_engine as LG
ROOT = os.path.normpath(os.path.join(HERE, '..', 'Docs')); R55 = os.path.join(ROOT, 'Corpus', 'ref55'); EX = os.path.join(ROOT, 'Examples')

ALIAS = {'Tunic': 'Tunix', 'EchoPointNova': 'EchoPointNove'}
def ref_image(key):
    key = ALIAS.get(key, key)
    for d in (os.path.join(EX, 'Fan-VHS-Covers', 'Reference-55-games'), EX):   # covers live in Examples/Fan-VHS-Covers/Reference-55-games (reorganised 2026-10-31); root = legacy fallback
        for ext in ('png', 'jpg'):
            p = os.path.join(d, f'{key}_1.{ext}')
            if os.path.exists(p): return Image.open(p).convert('RGB').resize((600, 900))
    return None

def steam_icon_hash(appid):
    p = os.path.join(R55, f'{appid}_iconhash.txt')
    if os.path.exists(p): return open(p).read().strip() or None
    import urllib.request, urllib.parse
    inp = json.dumps({"ids": [{"appid": appid}], "context": {"language": "english", "country_code": "US"}, "data_request": {"include_assets": True}})
    try: h = json.loads(urllib.request.urlopen(urllib.request.Request('https://api.steampowered.com/IStoreBrowseService/GetItems/v1?input_json=' + urllib.parse.quote(inp), headers={'User-Agent': 'Mozilla/5.0'}), timeout=20).read())['response']['store_items'][0]['assets'].get('community_icon', '')
    except Exception: h = ''
    open(p, 'w').write(h or ''); return h or None

def load(key, idx):
    md = sm.get_meta(idx['appid'], os.path.join(ROOT, 'Corpus', 'cache')); md['tags'] = tuple(md['tags']); md['all_tags'] = tuple(md['all_tags']); meta = v.Meta(**md)
    cap = Image.open(os.path.join(R55, f'{key}.jpg')).convert('RGB'); cap = cap.resize((600, 900), Image.LANCZOS) if cap.size != (600, 900) else cap
    hp = os.path.join(R55, f'{key}_hero.jpg'); lp = os.path.join(R55, f'{key}_logo.png')
    import sgdb_assets as SG
    if not os.path.exists(lp): lp = SG.fetch('logos', idx['appid']) or lp               # Steam has no logo.png -> SteamGridDB (best-scored official / white / black)
    if not os.path.exists(hp):
        hp = SG.fetch('heroes', idx['appid']) or hp
    icp = SG.fetch_icon(idx['appid'], steam_icon_hash(idx['appid']))
    try: sa = sm.fetch_studio_avatar(idx['appid'], os.path.join(ROOT, 'Corpus', 'studios'), os.path.join(ROOT, 'Corpus', 'cache'))
    except Exception: sa = None
    return meta, cap, dict(studio_avatar=Image.open(sa).convert('RGB') if sa else None, hero=Image.open(hp).convert('RGB') if os.path.exists(hp) else None, logo=LG.load_logo(lp) if os.path.exists(lp) else None, icon=Image.open(icp).convert('RGB') if icp else None)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--family', default='collector'); ap.add_argument('--only', nargs='*'); ap.add_argument('--per-sheet', type=int, default=3)
    ap.add_argument('--out'); ap.add_argument('--seed-offset', type=int, default=0); a = ap.parse_args()
    out = a.out or os.path.join(R55, 'out_' + a.family); os.makedirs(out, exist_ok=True); idx = json.load(open(os.path.join(R55, 'index.json')))
    keys = [k for k in idx if (not a.only or k in a.only) and idx[k]['capsule']]; pairs = []
    for k in keys:
        meta, cap, assets = load(k, idx[k]); seed = idx[k]['appid'] + a.seed_offset
        st = v.art_direct(cap, meta, seed) if a.family == 'auto' else v.Style(family=a.family, wear=1.0, profile='rental')
        r = v.render(cap, meta, seed, st, assets); r.save(os.path.join(out, f'{k}.png')); pairs.append((k, ref_image(k), r, assets['logo'] is not None, assets['hero'] is not None)); print(k, st.family, 'logo' if assets['logo'] else '-', 'hero' if assets['hero'] else '-', flush=True)
    n = a.per_sheet
    for i in range(0, len(pairs), n):
        ch = pairs[i:i + n]; s = Image.new('RGB', (610 * 2 * len(ch), 920), (28, 28, 28)); d = ImageDraw.Draw(s)
        for j, (k, ref, ours, lg, hr) in enumerate(ch):
            x = j * 1220
            if ref: s.paste(ref, (x, 20))
            s.paste(ours, (x + 610, 20)); d.text((x + 4, 4), f'{k}  (ref | ours)  logo={lg} hero={hr}', fill=(255, 255, 255))
        s.save(os.path.join(out, f'sheet_{i // n + 1:02d}.png'))
    print('done', len(pairs))

if __name__ == '__main__': main()
