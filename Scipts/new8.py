#!/usr/bin/env python3
"""Fresh-game corpus for critique rounds (not the 50 ref55 games, so tuning isn't biased to them).
  python new8.py fetch            download capsule/hero/logo (Steam CDN, SteamGridDB fallback), icon, studio avatar, meta -> Docs/Corpus/new8/
  load(key) -> (meta, cap, assets)  same shape as ref55.load;  review_sheet src 'new'
Files: Docs/Corpus/new8/<Key>.jpg (600x900 capsule) <Key>_hero.jpg <Key>_logo.png ; index.json {Key: {appid, capsule, hero, logo, meta}}"""
import os, sys, json, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
ROOT = os.path.normpath(os.path.join(HERE, '..', 'Docs')); N8 = os.path.join(ROOT, 'Corpus', 'new8'); os.makedirs(N8, exist_ok=True)
GAMES = {'HollowKnight': 367520, 'Celeste': 504230, 'StardewValley': 413150, 'DiscoElysium': 632470, 'HotlineMiami': 219150, 'Undertale': 391540, 'Cyberpunk2077': 1091500,
         'LeftForDead2': 550, 'ResidentEvil4': 2050650, 'Persona5Royal': 1687950, 'HiFiRush': 1817230, 'ObraDinn': 653530, 'Inscryption': 1092790, 'Balatro': 2379780,
         'VampireSurvivors': 1794680, 'DeadCells': 588650, 'Sekiro': 814380, 'Subnautica': 264710, 'Ultrakill': 1229490, 'RiskOfRain2': 632360, 'RimWorld': 294100,
         'Factorio': 427520, 'Cuphead': 268910, 'Stray': 1332010, 'SeaOfStars': 1244090, 'Portal1': 400,
         'Hades': 1145360, 'DaveTheDiver': 1868140, 'CultOfTheLamb': 1313140, 'Blasphemous': 774361, 'KatanaZero': 460950, 'NierAutomata': 524220, 'DarkSouls3': 374320, 'EldenRing': 1245620,
         'BaldursGate3': 1086940, 'OuterWilds': 753640, 'Doom2016': 379720, 'Control': 870780, 'Firewatch': 383870, 'Gris': 683320, 'HyperLightDrifter': 257850, 'Spelunky2': 418530}
CDN = 'https://cdn.cloudflare.steamstatic.com/steam/apps/%d/%s'
def get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30) as r: b = r.read()
        return b if len(b) > 1500 else None
    except Exception: return None
def fetch():
    import sgdb_assets as SG, steam_meta as sm, ref55
    idx = {}
    for k, a in GAMES.items():
        cp = os.path.join(N8, k + '.jpg'); hp = os.path.join(N8, k + '_hero.jpg'); lp = os.path.join(N8, k + '_logo.png')
        for p, names in ((cp, ('library_600x900_2x.jpg', 'library_600x900.jpg')), (hp, ('library_hero.jpg',)), (lp, ('logo.png', 'library_logo.png'))):
            if os.path.exists(p): continue
            for n in names:
                b = get(CDN % (a, n))
                if b: open(p, 'wb').write(b); break
        if not os.path.exists(lp):
            q = SG.fetch('logos', a)
            if q: open(lp, 'wb').write(open(q, 'rb').read())
        if not os.path.exists(hp):
            q = SG.fetch('heroes', a)
            if q: open(hp, 'wb').write(open(q, 'rb').read())
        try: SG.fetch_icon(a, ref55.steam_icon_hash(a))
        except Exception as e: print(k, 'icon', e)
        try: sm.fetch_studio_avatar(a, os.path.join(ROOT, 'Corpus', 'studios'), os.path.join(ROOT, 'Corpus', 'cache'))
        except Exception as e: print(k, 'avatar', e)
        try: m = sm.get_meta(a, os.path.join(ROOT, 'Corpus', 'cache'))['title']
        except Exception as e: m = k; print(k, 'meta', e)
        idx[k] = dict(appid=a, capsule=os.path.exists(cp), hero=os.path.exists(hp), logo=os.path.exists(lp), meta=m); print(k, idx[k], flush=True)
    json.dump(idx, open(os.path.join(N8, 'index.json'), 'w'), indent=1)
def load(key):
    import ref55
    old = ref55.R55; idx = json.load(open(os.path.join(N8, 'index.json')))
    try:
        ref55.R55 = N8; meta, cap, assets = ref55.load(key, idx[key]); a = idx[key]['appid']
        ip = os.path.join(ROOT, 'Corpus', 'sgdb', f'{a}_icon.png')
        if assets.get('icon') is None and os.path.exists(ip):
            from PIL import Image; assets['icon'] = Image.open(ip).convert('RGB')
        return meta, cap, assets, a
    finally: ref55.R55 = old
if __name__ == '__main__': fetch()
