#!/usr/bin/env python3
"""Game name -> Steam appid -> real metadata + logo + hero (what the plugin has in production for a game page), cached in Docs/Corpus/named/<appid>/.
  resolve('Elden Ring') -> 1245620      assets(appid) -> dict(meta=Meta, logo=RGBA|None, hero=RGB|None)
  python game_assets.py --names <names.json>   resolves every title in the json and writes appids.json next to it (reviewed by eye: it prints name -> Steam title)"""
import os, sys, json, io, re, difflib, urllib.request, urllib.parse, argparse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from PIL import Image
import steam_meta as sm, fetch_ref55 as FR
CACHE = os.path.normpath(os.path.join(HERE, '..', 'Docs', 'Corpus', 'named'))
def norm(s): return re.sub(r'[^a-z0-9 ]+', ' ', s.lower().replace('&', 'and')).split()
def resolve(name, min_ratio=.62):
    for term in (name, re.sub(r'\(.*?\)', '', name).strip(), name.split(':')[0]):
        try: j = json.loads(urllib.request.urlopen(urllib.request.Request('https://store.steampowered.com/api/storesearch/?term=' + urllib.parse.quote(term) + '&l=english&cc=US', headers=FR.UA), timeout=20).read())
        except Exception: continue
        best = None
        for it in j.get('items', []):
            if it.get('type') not in (None, 'app'): continue
            r = difflib.SequenceMatcher(None, ' '.join(norm(name)), ' '.join(norm(it['name']))).ratio()
            if best is None or r > best[0]: best = (r, it['id'], it['name'])
        if best and best[0] >= min_ratio: return best[1], best[2], round(best[0], 2)
    return None
def assets(appid):
    d = os.path.join(CACHE, str(appid)); os.makedirs(d, exist_ok=True); out = {}
    md = sm.get_meta(appid, os.path.join(CACHE, 'meta')); md['tags'] = tuple(md['tags']); md['all_tags'] = tuple(md['all_tags']); import vhs_engine as v; out['meta'] = v.Meta(**md)
    it = FR.items(appid); a = it.get('assets', {}) or {}; fmt = a.get('asset_url_format', '')
    def grab(fn, names, fixed, minb):
        p = os.path.join(d, fn)
        if os.path.exists(p): return p
        for nm in names:
            if nm and fmt:
                b = FR.get('https://shared.fastly.steamstatic.com/store_item_assets/' + fmt.replace('${FILENAME}', nm))
                if b and len(b) > minb: open(p, 'wb').write(b); return p
        for u in fixed:
            b = FR.get(u)
            if b and len(b) > minb: open(p, 'wb').write(b); return p
        return None
    lp = grab('logo.png', [a.get('library_logo')], [f'https://cdn.akamai.steamstatic.com/steam/apps/{appid}/logo.png', f'https://cdn.akamai.steamstatic.com/steam/apps/{appid}/library_logo.png'], 1500)
    hp = grab('hero.jpg', [a.get('library_hero_2x'), a.get('library_hero')], [f'https://cdn.akamai.steamstatic.com/steam/apps/{appid}/library_hero.jpg'], 5000)
    cp = grab('capsule.jpg', [a.get('library_capsule_2x'), a.get('library_capsule')], [f'https://cdn.akamai.steamstatic.com/steam/apps/{appid}/library_600x900_2x.jpg', f'https://cdn.akamai.steamstatic.com/steam/apps/{appid}/library_600x900.jpg'], 5000)
    out['capsule'] = Image.open(cp).convert('RGB') if cp else None                         # the 600x900 library capsule: the plugin's real input
    out['logo'] = Image.open(lp).convert('RGBA') if lp else None
    if hp: im = Image.open(hp).convert('RGB'); im.thumbnail((2400, 1000)); out['hero'] = im
    else: out['hero'] = None
    return out
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--names', required=True); a = ap.parse_args(); names = json.load(open(a.names, encoding='utf-8')); res = {}
    for f, n in names.items():
        r = resolve(n); res[f] = dict(name=n, appid=r[0] if r else None, steam=r[2] if False else (r[1] if r else None), ratio=r[2] if r else 0); print(f'{n[:40]:40s} -> {r}', flush=True)
    json.dump(res, open(os.path.join(os.path.dirname(a.names), 'appids.json'), 'w'), indent=1)
if __name__ == '__main__': main()
