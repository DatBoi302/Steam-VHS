#!/usr/bin/env python3
"""Steam metadata -> vhs_engine.Meta.   (stdlib only; every response is cached on disk so each app is fetched once)
Sources, all public / keyless:
  appdetails   store.steampowered.com/api/appdetails?appids=ID&l=english&cc=us   name, developers, publishers, release_date, genres, categories,
                                                                                  required_age, ratings (esrb/pegi), content_descriptors, metacritic, short_description, is_free
  appreviews   store.steampowered.com/appreviews/ID?json=1&num_per_page=0       query_summary: total_positive / total_reviews  (user score)
  store page   store.steampowered.com/app/ID/  (age-gate cookies)                InitAppTagModal([...]) = the community tags, the ones the store shows (Horror, Anime, Souls-like ...)
  capsule      cdn.akamai.steamstatic.com/steam/apps/ID/library_600x900.jpg      the 600x900 library capsule (fallbacks: _2x, header)
Rate limit: appdetails ~200 req / 5 min per IP. We sleep >=1.1 s between uncached calls.
usage: python steam_meta.py 553850 374320 [--cache DIR] [--capsules DIR]"""
import json, os, re, sys, time, argparse, urllib.request, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) VHS-Stylizer/0.1'
_last = [0.]

def _get(url, headers=None, binary=False, tries=3):
    for k in range(tries):
        wait = 1.1 - (time.time() - _last[0])
        if wait > 0: time.sleep(wait)
        _last[0] = time.time()
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=25) as r: b = r.read()
            return b if binary else b.decode('utf8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code in (404, 403): return None
            time.sleep(2 * (k + 1))
        except Exception: time.sleep(2 * (k + 1))
    return None

def _cached(cache, name, fn):
    p = os.path.join(cache, name)
    if os.path.exists(p):
        return json.load(open(p, encoding='utf8'))
    v = fn()
    if v is not None:
        os.makedirs(cache, exist_ok=True); json.dump(v, open(p, 'w', encoding='utf8'))
    return v

def fetch_raw(appid, cache):
    def details():
        t = _get(f'https://store.steampowered.com/api/appdetails?appids={appid}&l=english&cc=us')
        try: j = json.loads(t) if t else {}
        except ValueError: j = {}
        e = j.get(str(appid), {})
        return e.get('data') if e.get('success') else None
    def reviews():
        t = _get(f'https://store.steampowered.com/appreviews/{appid}?json=1&num_per_page=0&language=all&purchase_type=all')
        try: return (json.loads(t).get('query_summary') if t else None)
        except ValueError: return None                                  # rate-limited / HTML answer: no review summary, not a crash
    def tags():
        t = _get(f'https://store.steampowered.com/app/{appid}/?l=english', {'Cookie': 'birthtime=631152001; lastagecheckage=1-0-1990; wants_mature_content=1; mature_content=1'})
        if not t: return None
        m = re.search(r'InitAppTagModal\(\s*\d+,\s*(\[.*?\]),\s*\[', t, re.S) or re.search(r'InitAppTagModal\(\s*\d+,\s*(\[.*?\])', t, re.S)
        if not m: return None
        try: return [x['name'] for x in json.loads(m.group(1))]
        except Exception: return None
    return dict(appid=appid, details=_cached(cache, f'{appid}_details.json', details), reviews=_cached(cache, f'{appid}_reviews.json', reviews), tags=_cached(cache, f'{appid}_tags.json', tags))

# ---- mapping -------------------------------------------------------------------------------------------------------------------------------
ESRB = {'rp': '', 'ec': 'ALL', 'e': 'ALL', 'e10': '10+', 't': '13+', 'm': '17+', 'ao': '18+'}
SLOGAN_BY_TAG = {  # original taglines keyed by (lower-case) store tag / genre; user-tag order decides which wins
    'horror': 'YOU ARE NOT ALONE', 'survival horror': 'NO ONE HEARS YOU', 'psychological horror': 'TRUST NOTHING', 'souls-like': 'PREPARE TO PERISH', 'dark fantasy': 'DARKNESS REMEMBERS',
    'roguelike': 'DIE. LEARN. REPEAT.', 'roguelite': 'ONE MORE RUN', 'action roguelike': 'DIE. LEARN. REPEAT.', 'roguelike deckbuilder': 'DRAW YOUR DESTINY', 'deckbuilding': 'DRAW YOUR DESTINY',
    'metroidvania': 'EXPLORE EVERY SHADOW', 'precision platformer': 'ONE MORE TRY', 'platformer': 'JUMP RIGHT IN', 'pixel graphics': 'PIXEL PERFECT', 'farming sim': 'HARVEST DAYS',
    'life sim': 'LIVE THE DREAM', 'open world': 'NO MAP. NO LIMITS.', 'space': 'LOST IN THE VOID', 'story rich': 'EVERY CHOICE COUNTS', 'detective': 'TRUST NO ONE', 'cyberpunk': 'WELCOME TO TOMORROW',
    'anime': 'THE STORY CONTINUES', 'jrpg': 'A LEGEND UNFOLDS', 'racing': 'FLOOR IT', 'puzzle': 'THINK AGAIN', 'falling blocks': 'STACK THE ODDS', 'rpg': 'YOUR LEGEND AWAITS',
    'social deduction': 'SOMEONE IS LYING', 'online co-op': 'BETTER TOGETHER', 'co-op': 'BETTER TOGETHER', 'third-person shooter': 'LOCK. LOAD. LIVE.', 'fps': 'FAST. LOUD. LETHAL.', 'shooter': 'LOCK. LOAD. LIVE.',
    'strategy': 'OUTPLAY EVERYONE', 'rts': 'OUTPLAY EVERYONE', 'sandbox': 'BUILD YOUR WORLD', 'survival': 'SURVIVE THE NIGHT', 'mystery': 'THE TRUTH IS OUT THERE', 'exploration': 'BEYOND THE HORIZON',
    'cult': 'JOIN THE FLOCK', 'cute': 'ADORABLY WICKED', 'violent': 'TURN IT UP', 'gore': 'RIP AND TEAR', 'adventure': 'THE ADVENTURE BEGINS', 'action': 'MAXIMUM IMPACT', 'indie': 'MADE WITH HEART'}
SKIP_TAGS = {'nudity', 'sexual content', 'mature', 'great soundtrack', 'singleplayer', 'multiplayer', 'atmospheric', 'difficult', 'female protagonist', 'story rich', 'choices matter',
             'multiple endings', 'funny', 'replay value', 'colorful', 'early access', 'free to play', 'controller', 'local multiplayer', 'online co-op', 'pvp', 'pve', 'co-op', 'casual',
             'pixel graphics', 'indie', '2d', '3d', 'fast-paced', 'local co-op', 'co-op campaign', 'cinematic', 'stylized', 'based on a novel', 'open world survival craft', 'third person', 'first-person', 'perma death', 'beautiful', 'cartoony'}      # round 12 (de-slop): store-page descriptors that say nothing on a tape sleeve (PIXEL GRAPHICS // INDIE // 2D)

def first_sentence_tagline(desc, name=''):
    """stores often open with a real marketing line ('Dig, fight, explore, build!'): accept the first sentence when it is short and not a description"""
    t = re.sub(r'<[^>]+>', '', desc or '').strip(); m = re.match(r'(.{8,38}?[.!?])(\s|$)', t)
    if not m: return ''
    s_ = m.group(1).strip(); low = s_.lower()
    if name and name.lower().split(':')[0][:12] in low: return ''
    if re.search(r'(is an?|are the|is the|adds|expansion|features|you are|you play|set in|based on)', low): return ''
    return s_.rstrip('.').upper()

def load_taglines():
    p = os.path.join(HERE, '..', 'Resources', 'taglines.json')
    try: return {k: v for k, v in json.load(open(p, encoding='utf8')).items() if not k.startswith('_')}
    except Exception: return {}

def make_slogan(tags, desc='', appid=0, name='', override=None, curated=None, invent=False):
    if override: return override.upper()
    cur = load_taglines() if curated is None else curated
    if str(appid) in cur: return cur[str(appid)].upper()
    ex = first_sentence_tagline(desc, name)
    if ex: return ex
    if not invent: return ''                                     # no real line known: print the tags instead of an invented slogan
    for t in tags:
        if t.lower() in SLOGAN_BY_TAG: return SLOGAN_BY_TAG[t.lower()]
    return ''

def clean_company(n):
    n = re.sub(r',?\s+(Inc\.?|LLC|L\.L\.C\.|Ltd\.?|Limited|Co\.?|Corp\.?|GmbH|S\.A\.|AB|Pty)\b\.?', '', n or '', flags=re.I).strip(' ,')
    return re.sub(r'\s{2,}', ' ', n)

GENERIC_SUB = {'remake', 'remastered', 'remaster', 'reloaded', 'redux', 'rebirth', 'definitive', 'ultimate', 'complete', 'special', 'deluxe', 'edition', 'collection', 'enhanced', 'anniversary', 'goty', 'classic', 'origins'}
EDITION_TAIL = re.compile(r'\s+(game of the year|goty|definitive|complete|deluxe|enhanced|special|ultimate|gold|legendary|anniversary|remastered|director.s cut).*$', re.I)
def split_title(name):
    """(title, subtitle). Short 'Franchise: Name' pairs stay whole ('Kingdom Come: Deliverance'); a numbered franchise prefix of 3+ words with a one-word name ('The Elder Scrolls IV: Oblivion') is titled by the name; otherwise the part before the colon"""
    name = re.sub(r'[™®©�]', '', name or '').strip()
    p = re.split(r'\s+-\s+|:\s+', name, maxsplit=1)
    if not (len(p) == 2 and len(p[0]) >= 4): return name, ''
    a, b = p[0].strip(), EDITION_TAIL.sub('', p[1].strip()).strip()
    if not b or b.lower().split()[0] in GENERIC_SUB: return a, p[1].strip()
    if len(a.split()) >= 3 and re.search(r'(\d+|[IVX]{1,5})$', a) and len(b.split()) == 1 and len(b) >= 6: return b, a
    if len(a) + len(b) + 2 <= 26: return f'{a}: {b}', ''
    return a, b

def players_badge(cats, free):
    ids = {c['id'] for c in cats or []}; low = {c['description'].lower() for c in cats or []}
    if free: return 'FREE TO PLAY'
    if 20 in ids or 'mmo' in low: return 'MMO'
    if 38 in ids or 9 in ids or any('co-op' in x for x in low): return 'CO-OP'
    if 36 in ids or any('pvp' in x for x in low): return 'ONLINE PVP'
    if 1 in ids or 'multi-player' in low: return 'MULTIPLAYER'
    if 2 in ids or 'single-player' in low: return '1 PLAYER'
    return ''

def rating_text(d):
    try: age = int(d.get('required_age') or 0)
    except Exception: age = 0
    if age: return f'{age}+'
    r = d.get('ratings') or {}
    if 'esrb' in r:
        v = ESRB.get(str(r['esrb'].get('rating', '')).lower(), '')
        if v: return v
    if 'pegi' in r and str(r['pegi'].get('rating', '')).isdigit(): return f"{int(r['pegi']['rating'])}+"
    ids = set((d.get('content_descriptors') or {}).get('ids') or [])
    return '18+' if ids & {1, 2, 5} else ''

def to_meta_dict(raw, tagline=None):
    """-> plain dict of vhs_engine.Meta fields (keeps this module importable without PIL/numpy)"""
    d = raw.get('details') or {}; rv = raw.get('reviews') or {}
    title, sub = split_title(d.get('name') or f"APP {raw['appid']}"); devs = d.get('developers') or []; pubs = d.get('publishers') or []
    dev = clean_company(devs[0]) if devs else 'Unknown Studio'; pub = clean_company(pubs[0]) if pubs and clean_company(pubs[0]) != dev else ''
    m = re.search(r'(19|20)\d\d', (d.get('release_date') or {}).get('date', '')); year = m.group(0) if m else '2026'
    genres = [g['description'] for g in d.get('genres', [])]; utags = raw.get('tags') or []
    allt = tuple(dict.fromkeys(utags + genres)); tags = tuple(t for t in allt if t.lower() not in SKIP_TAGS)[:5] or ('Action',)
    mc = (d.get('metacritic') or {}).get('score'); tot = rv.get('total_reviews') or 0; pos = rv.get('total_positive') or 0
    score = f'{int(mc)}|CRITIC SCORE' if mc else (f'{round(100 * pos / tot)}%|USER SCORE' if tot >= 200 else '')
    ini = ''.join(w[0] for w in re.findall(r'[A-Za-z0-9]+', title)[:2]).upper() or 'V'
    return dict(title=title.upper(), dev=dev, publisher=pub, year=year, tags=tags, badge=players_badge(d.get('categories'), d.get('is_free')), slogan=make_slogan(allt, d.get('short_description', ''), raw['appid'], d.get('name', ''), tagline), subtitle=sub.upper(), all_tags=allt,
                rating=rating_text(d), score=score, catno=f"{ini}-{int(raw['appid']) % 10000:04d}", runtime=f"{90 + int(raw['appid']) % 61} MIN", appid=int(raw['appid']))

def studio_slugs(appid, cache):
    """developer / publisher store-page slugs from the app page (links `/developer/<slug>`, `/publisher/<slug>`). cached"""
    def f():
        t = _get(f'https://store.steampowered.com/app/{appid}/?l=english', {'Cookie': 'birthtime=631152001; lastagecheckage=1-0-1990; wants_mature_content=1'})
        if not t: return None
        out = {'developer': [], 'publisher': []}
        for kind, slug in re.findall(r'href="https://store\.steampowered\.com/(developer|publisher)/([^"?/]+)', t):
            if slug not in out[kind]: out[kind].append(slug)
        return out
    return _cached(cache, f'{appid}_studios.json', f) or {'developer': [], 'publisher': []}

def fetch_studio_avatar(appid, dest, cache=None, prefer='developer'):
    """the studio's own Steam avatar (184x184, usually its logo mark): found via the app page's developer / publisher links, then the store page's og:image. returns path or None.
    Priority developer > publisher (set prefer='publisher' to flip). One file per slug: Docs/Corpus/studios/<slug>.jpg"""
    cache = cache or os.path.join(HERE, '..', 'Docs', 'Corpus', 'cache'); os.makedirs(dest, exist_ok=True); sl = studio_slugs(appid, cache); order = [prefer, 'publisher' if prefer == 'developer' else 'developer']
    for kind in order:
        for slug in sl.get(kind, []):
            p = os.path.join(dest, f'{slug.lower()}.jpg')
            if os.path.exists(p): return p
            t = _get(f'https://store.steampowered.com/{kind}/{slug}', {'Cookie': 'birthtime=631152001; lastagecheckage=1-0-1990'})
            m = re.search(r'property="og:image"\s+content="(https://avatars[^"]+)"', t or '')
            if m:
                b = _get(m.group(1), binary=True)
                if b and len(b) > 1500: open(p, 'wb').write(b); return p
    return None

def fetch_capsule(appid, dest):
    os.makedirs(dest, exist_ok=True); p = os.path.join(dest, f'{appid}.jpg')
    if os.path.exists(p): return p
    for name in ('library_600x900.jpg', 'library_600x900_2x.jpg'):
        b = _get(f'https://cdn.akamai.steamstatic.com/steam/apps/{appid}/{name}', binary=True)
        if b and len(b) > 5000: open(p, 'wb').write(b); return p
    return None

def get_meta(appid, cache=None, tagline=None):
    cache = cache or os.path.join(HERE, '..', 'Docs', 'Corpus', 'cache'); return to_meta_dict(fetch_raw(appid, cache), tagline)

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('appids', nargs='+', type=int); ap.add_argument('--cache'); ap.add_argument('--capsules')
    a = ap.parse_args()
    for i in a.appids:
        md = get_meta(i, a.cache); print(json.dumps(md, ensure_ascii=False))
        if a.capsules: print('capsule:', fetch_capsule(i, a.capsules))
