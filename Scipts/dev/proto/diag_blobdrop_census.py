import sys, csv
sys.path.insert(0, 'Scipts'); sys.path.insert(0, 'Scipts/dev')
import numpy as np, cv2
import logo_engine as LG
from engine.title_erase import trim_logo
from logo_spine_sheet import logo_path

def blobby(q, Hmax, Wmax=10**9, parts=()):
    if q.height >= .55 * Hmax: return False
    if q.width >= Wmax: return False
    a = np.asarray(q.convert('RGBA'), np.float32); m = a[..., 3] > 128
    if not m.any(): return False
    fill = float(m.mean())
    if fill > .8: return True
    if any(r is not q and .75 <= r.width / q.width <= 1.33 and .5 * q.height <= r.height <= 2 * q.height for r in parts): return False
    lum = (a[..., :3] * np.array([.2126, .7152, .0722], np.float32)).sum(2)
    dist = cv2.distanceTransform(m.astype(np.uint8), cv2.DIST_L2, 5); stroke = 2 * float(dist[m].mean())
    if float(lum[m].mean()) / 255 > .65 and fill > .4 and stroke > 8 and cv2.connectedComponentsWithStats(m.astype(np.uint8), 8)[0] - 1 >= 20: return True
    if q.height < .15 * Hmax and fill < .25 and stroke < 2.8: return True
    return False

orig = LG._stack_finish
hits = []
def spy(parts, h):
    Hmax = max(q.height for q in parts); Wmax = max(q.width for q in parts)
    dropped = [i for i, q in enumerate(parts) if blobby(q, Hmax, Wmax, parts)]
    if dropped:
        hits.append((CURRENT[0], [(q.width, q.height) for q in parts], dropped))
    return orig(parts, h)
LG._stack_finish = spy

CURRENT = [None]
ids = []
with open('Review/live/logo_scan/logos.csv', encoding='utf-8') as f:
    for row in csv.DictReader(f):
        ids.append(int(row['appid']))
print('census ids:', len(ids))
n_ok = n_none = n_err = 0
for aid in ids:
    p = logo_path(aid)
    if not p: continue
    CURRENT[0] = aid
    try:
        lg = LG.crisp(trim_logo(LG.load_logo(p)))
        ln = LG.stack_line(lg)
        if ln: n_ok += 1
        else: n_none += 1
    except Exception as e:
        n_err += 1; hits.append((aid, f'ERROR {e}', []))
print(f'stack ok={n_ok} none={n_none} err={n_err}')
print(f'blob-drop triggers: {len(hits)}')
for aid, parts, dropped in hits:
    print(aid, parts, 'drop idx', dropped)
