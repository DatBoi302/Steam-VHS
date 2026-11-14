"""Games for the preview cards that are not in the ref55 corpus: a name -> (appid, optional capsule override) registry.
  load('FalloutNewVegas') -> (meta, capsule 600x900 RGB, assets dict(hero, logo, icon, studio_avatar))  - same shape as ref55.load
Everything is read from the on-disk caches (Docs/Corpus/named/<appid>/ via game_assets, Docs/Corpus/cache metadata); the first call for an unseen appid may fetch."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from PIL import Image
import steam_meta as sm, logo_engine as LG, vhs_engine as v
ROOT = os.path.normpath(os.path.join(HERE, '..', 'Docs'))
REF = os.path.join(ROOT, 'Examples', 'RoadMapRef')
GAMES = {
    'FalloutNewVegas': dict(appid=22380),
    'HellDivers2': dict(appid=553850, capsule=os.path.join(REF, 'HELLDIVERS2_Capsule.png')),       # the owner's 600x900 capsule (the corpus copy is a 300x450 upscale)
}
def load(key):
    g = GAMES[key]; import game_assets as GA; a = GA.assets(g['appid']); meta = a['meta']
    cap = Image.open(g['capsule']).convert('RGB') if g.get('capsule') else a['capsule']
    if cap is None: raise RuntimeError(f'no capsule for {key}')
    if cap.size != (600, 900): cap = cap.resize((600, 900), Image.LANCZOS)
    lp = os.path.join(ROOT, 'Corpus', 'named', str(g['appid']), 'logo.png')
    logo = LG.load_logo(lp) if os.path.exists(lp) else None
    try: sa = sm.fetch_studio_avatar(g['appid'], os.path.join(ROOT, 'Corpus', 'studios'), os.path.join(ROOT, 'Corpus', 'cache')); sa = Image.open(sa).convert('RGB') if sa else None
    except Exception: sa = None
    icon = None
    try:                                                                                              # the game's own community icon, through the same cached fetcher the corpus uses
        import sgdb_assets as SG, ref55
        icp = SG.fetch_icon(g['appid'], ref55.steam_icon_hash(g['appid'])); icon = Image.open(icp).convert('RGB') if icp else None
    except Exception: icon = None
    return meta, cap, dict(studio_avatar=sa, hero=a.get('hero'), logo=logo, icon=icon)
