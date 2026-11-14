#!/usr/bin/env python3
"""Name the fan-made SGDB covers: OCR the baked text (RapidOCR), take the biggest lines (and pairs of neighbouring big lines = two-line titles), search the Steam store, accept the best match above a similarity cut.
Writes Docs/Examples/Fan-VHS-Covers/SGDB_NAMES.json {id: {file, ocr: [...], name, appid, ratio}}; unresolved ids have appid null (look at them by eye / ask a cheap vision pass).
  python sgdb_names.py [--limit N] [--resume]"""
import os, sys, json, re, time, difflib, argparse, urllib.request, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
from PIL import Image
FAN = os.path.normpath(os.path.join(HERE, '..', 'Docs', 'Examples', 'Fan-VHS-Covers')); UA = {'User-Agent': 'Mozilla/5.0'}
STOP = set('vhs hi fi stereo rental pal secam ntsc dolby system video cassette home entertainment presents a production rated mature everyone teen pc game games steam be kind please rewind high grade premium series official'.split())
def norm(s): return ' '.join(re.sub(r'[^a-z0-9 ]+', ' ', s.lower().replace('&', 'and')).split())
def search(term):
    try: j = json.loads(urllib.request.urlopen(urllib.request.Request('https://store.steampowered.com/api/storesearch/?term=' + urllib.parse.quote(term) + '&l=english&cc=US', headers=UA), timeout=20).read()); time.sleep(.35); return [(i['id'], i['name']) for i in j.get('items', []) if i.get('type') in (None, 'app')][:6]
    except Exception: time.sleep(2); return []
def lines(ocr, im):
    res, _ = ocr(np.asarray(im.convert('RGB'))); out = []
    for box, txt, conf in (res or []):
        if float(conf) < .55 or len(txt.strip()) < 3: continue
        xs = [p[0] for p in box]; ys = [p[1] for p in box]; w, h = max(xs) - min(xs), max(ys) - min(ys); out.append((txt.strip(), h * max(w, h) , min(ys), min(xs), max(h, 1)))
    return sorted(out, key=lambda t: -t[1])
def candidates(L):
    c = []; top = [l for l in L if norm(l[0]) and set(norm(l[0]).split()) - STOP][:5]
    for l in top[:4]: c.append(l[0])
    for a in top[:4]:
        for b in top[:4]:
            if a is not b and abs(a[2] - b[2]) < 2.6 * max(a[4], b[4]) and a[2] < b[2]: c.append(a[0] + ' ' + b[0])
    seen = []; [seen.append(x) for x in c if x not in seen]; return seen[:6]
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--limit', type=int, default=0); ap.add_argument('--resume', action='store_true'); a = ap.parse_args()
    from rapidocr_onnxruntime import RapidOCR; ocr = RapidOCR(); idx = json.load(open(os.path.join(FAN, 'SGDB_INDEX.json'))); out_p = os.path.join(FAN, 'SGDB_NAMES.json')
    res = json.load(open(out_p)) if (a.resume and os.path.exists(out_p)) else {}; n = 0
    for k, v in idx.items():
        if k in res: continue
        if a.limit and n >= a.limit: break
        n += 1; im = Image.open(os.path.join(FAN, v['file'])).convert('RGB'); L = lines(ocr, im); cands = candidates(L); best = (0., None, None, None); alts = []; ctoks = set(w for l in L[:8] for w in norm(l[0]).split()) - STOP
        for t in cands:
            tn = norm(t).replace(' ', '')
            for appid, name in search(t):
                nn = norm(name).replace(' ', ''); r = difflib.SequenceMatcher(None, tn, nn).ratio()
                if len(tn) >= 7 and (tn in nn or nn.startswith(tn)): r = max(r, .9 - .1 * abs(len(nn) - len(tn)) / max(len(nn), 1))
                ntoks = set(norm(name).split()) - STOP
                if ntoks and len(ctoks) >= 2:
                    ov = len([w for w in ntoks if w in ctoks or any(c.startswith(w[:4]) for c in ctoks if len(c) >= 4 and len(w) >= 4)]) / len(ntoks)
                    if ov >= .6: r = max(r, .55 + .45 * ov)
                alts.append((round(r, 2), appid, name))
                if r > best[0]: best = (r, appid, name, t)
            if best[0] >= .95: break
        ok = best[0] >= .72; res[k] = dict(file=v['file'], ocr=cands[:3], name=best[2] if ok else None, appid=best[1] if ok else None, ratio=round(best[0], 2), via=best[3] if ok else None, short=bool(best[3] and len(norm(best[3]).replace(' ', '')) <= 6), alts=sorted(set(alts), reverse=True)[:3])
        print(k, '->', res[k]['name'], res[k]['ratio'], cands[:2], flush=True)
        if n % 20 == 0: json.dump(res, open(out_p, 'w'), indent=1)
    json.dump(res, open(out_p, 'w'), indent=1); print('done', len(res), 'resolved', sum(1 for r in res.values() if r['appid']))
if __name__ == '__main__': main()
