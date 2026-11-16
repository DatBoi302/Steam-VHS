"""SteamGridDB asset source for the VHS engine: logos (title) and heroes (title-free key art) for games where Steam's own files are missing or weak.
Mirrors what the plugin does (Bearer key, read endpoints `logos/steam/<appid>`, `heroes/steam/<appid>`), disk-cached.  usage: python sgdb_assets.py <appid> [...]  (key: env SGDB_KEY or F:\\API Tokens\\Steam GridDB.txt)

Selection policy (pick_logo / pick_hero):
  logos : drop nsfw / humor / epilepsy / animated (webm) ; prefer style  official > white > black > custom ; inside a style the highest `score` (upvotes - downvotes) ;
          reject logos whose aspect ratio is extreme (< .6 or > 9) or tiny (< 200 px wide).
  heroes: same filters ; prefer `alternate` / `blurred` / `materials` last ; aspect ~ 1.9-3.3 (wide) ; highest score ; heroes with a baked title cannot be told apart from clean ones by metadata,
          so the engine's `hero_ok` gate + the user's choice (plugin UI) decide.
The USER'S OWN logo (Adjust-Logo / custom logo override in Steam, `steamloopback.host/customimages/<appid>logo.png` in the plugin) always wins over both: see Docs/guides/INTEGRATION.md."""
import os, sys, json, io, time, urllib.request, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, '..', 'Docs', 'Corpus', 'sgdb')); os.makedirs(ROOT, exist_ok=True)
API = 'https://www.steamgriddb.com/api/v2/'
STYLE_RANK = {'official': 0, 'white': 1, 'black': 2, 'custom': 3}; HERO_STYLE_RANK = {'alternate': 0, 'material': 1, 'blurred': 2}
_last = [0.]

def key():
    k = os.environ.get('SGDB_KEY') or os.environ.get('SGDB_API_KEY')
    if k: return k.strip()
    for p in (r'F:\API Tokens\Steam GridDB.txt',):
        if os.path.exists(p): return open(p, encoding='utf8').read().strip()
    return ''

def _get(url, bearer=None, binary=False):
    w = .35 - (time.time() - _last[0])
    if w > 0: time.sleep(w)
    _last[0] = time.time(); h = {'User-Agent': 'VHS-Stylizer/0.1', 'Accept': 'application/json'}
    if bearer: h['Authorization'] = 'Bearer ' + bearer
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=30) as r: b = r.read()
        return b if binary else b.decode('utf8', 'replace')
    except urllib.error.HTTPError as e: return None if e.code in (404, 403) else None
    except Exception: return None

def list_assets(kind, appid):
    """kind: 'logos' | 'heroes' | 'grids' -> list of SGDB items (cached)"""
    p = os.path.join(ROOT, f'{appid}_{kind}.json')
    if os.path.exists(p): return json.load(open(p, encoding='utf8'))
    q = {'logos': 'logos/steam/%d?types=static&nsfw=false&humor=false&epilepsy=false', 'icons': 'icons/steam/%d?types=static&nsfw=false&humor=false', 'heroes': 'heroes/steam/%d?types=static&nsfw=false&humor=false&epilepsy=false', 'grids': 'grids/steam/%d?dimensions=600x900&types=static&nsfw=false&humor=false'}[kind] % appid
    t = _get(API + q, key()); items = []
    if t:
        try:
            j = json.loads(t); items = j.get('data', []) if j.get('success') else []
        except Exception: items = []
    json.dump(items, open(p, 'w', encoding='utf8')); return items

PREF_LANG = 'en'
ODD_NOTES = ('shadow', 'purple', 'edited', 'translated', 'traduz', 'fan', 'update', 'remake', 'recolor', 'alt', 'inverted', 'glow', 'outline')

def _note_penalty(i):
    n = (i.get('notes') or '').lower(); return 0 if not n else (1 if any(w in n for w in ODD_NOTES) else .4)

def pick_logo(items, lang=None):
    lang = lang or PREF_LANG
    ok = [i for i in items if not (i.get('nsfw') or i.get('humor') or i.get('epilepsy')) and str(i.get('mime', '')).startswith('image/') and 'webm' not in str(i.get('mime', ''))
          and i.get('width', 0) >= 200 and .6 <= i['width'] / max(i.get('height', 1), 1) <= 9.]
    ok.sort(key=lambda i: (i.get('language', 'en') != lang, STYLE_RANK.get(i.get('style'), 9), _note_penalty(i), -(i.get('score') or 0), -min(i.get('width', 0), 2400), -(i.get('upvotes') or 0)))
    return ok[0] if ok else None

def pick_hero(items):
    ok = [i for i in items if not (i.get('nsfw') or i.get('humor') or i.get('epilepsy')) and 1.7 <= i.get('width', 1) / max(i.get('height', 1), 1) <= 3.4 and i.get('width', 0) >= 1200]
    ok.sort(key=lambda i: (i.get('language', 'en') != PREF_LANG, HERO_STYLE_RANK.get(i.get('style'), 0), _note_penalty(i), -(i.get('score') or 0), -min(i.get('width', 0), 3840), -(i.get('upvotes') or 0)))
    return ok[0] if ok else None

def fetch(kind, appid):
    """download the best asset to Docs/Corpus/sgdb/<appid>_<kind>.<ext>; returns path or None"""
    pick = (pick_logo if kind == 'logos' else pick_hero)(list_assets(kind, appid))
    if not pick: return None
    ext = 'png' if 'png' in pick.get('mime', '') or kind == 'logos' else 'jpg'; out = os.path.join(ROOT, f'{appid}_{ {"logos": "logo", "heroes": "hero"}[kind] }.{ext}')
    if os.path.exists(out): return out
    b = _get(pick['url'], binary=True)
    if not b or len(b) < 1500: return None
    open(out, 'wb').write(b); json.dump({k: pick.get(k) for k in ('id', 'style', 'score', 'width', 'height', 'mime', 'url')}, open(out + '.json', 'w')); return out

def fetch_icon(appid, steam_hash=None):
    """the game's ICON (square): Steam community icon `_full.jpg` (184px) when the hash is known, else the best SGDB png icon >= 128px. returns path or None"""
    out = os.path.join(ROOT, f'{appid}_icon.png')
    if os.path.exists(out): return out
    if steam_hash:
        b = _get(f'https://cdn.fastly.steamstatic.com/steamcommunity/public/images/apps/{appid}/{steam_hash}_full.jpg', binary=True)
        if b and len(b) > 1500: open(out, 'wb').write(b); return out
    ok = [i for i in list_assets('icons', appid) if 'png' in str(i.get('mime', '')) and i.get('width', 0) >= 128 and not (i.get('nsfw') or i.get('humor'))]
    ok.sort(key=lambda i: (i.get('language', 'en') != PREF_LANG, STYLE_RANK.get(i.get('style'), 9), -(i.get('score') or 0), -min(i.get('width', 0), 512)))
    if ok:
        b = _get(ok[0]['url'], binary=True)
        if b and len(b) > 1000: open(out, 'wb').write(b); return out
    return None

if __name__ == '__main__':
    for a in sys.argv[1:]:
        i = int(a); print(i, 'logo:', fetch('logos', i), 'hero:', fetch('heroes', i))
