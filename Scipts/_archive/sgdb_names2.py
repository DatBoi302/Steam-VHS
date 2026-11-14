#!/usr/bin/env python3
"""Second pass for the SGDB name run: covers whose OCR was a near-miss (C4bERpuNK, DEADSCELLS ...) are looked up through SteamGridDB's own fuzzy autocomplete
(SGDB_API_KEY from the environment, or the Windows user env), then the exact SGDB name is searched on the Steam store for the appid. Only fills entries where appid is null.
  python sgdb_names2.py [--limit N]"""
import os, sys, json, re, time, difflib, argparse, subprocess, urllib.request, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sgdb_names as SN
FAN = SN.FAN; UA = SN.UA
def key():
    k = os.environ.get('SGDB_API_KEY')
    if not k:
        try: k = subprocess.run(['powershell', '-NoProfile', '-Command', "[Environment]::GetEnvironmentVariable('SGDB_API_KEY','User')"], capture_output=True, text=True, timeout=20).stdout.strip()
        except Exception: k = ''
    return k
def autocomplete(term, k):
    try:
        r = urllib.request.Request('https://www.steamgriddb.com/api/v2/search/autocomplete/' + urllib.parse.quote(term), headers={'Authorization': 'Bearer ' + k, 'User-Agent': 'Mozilla/5.0'})
        j = json.loads(urllib.request.urlopen(r, timeout=20).read()); time.sleep(.3); return [x['name'] for x in j.get('data', [])[:5]]
    except Exception: time.sleep(1.5); return []
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--limit', type=int, default=0); a = ap.parse_args(); k = key()
    if not k: print('no SGDB_API_KEY'); return
    p = os.path.join(FAN, 'SGDB_NAMES.json'); res = json.load(open(p, encoding='utf-8')); n = fixed = 0
    for i, v in res.items():
        if v.get('appid') or not v.get('ocr'): continue
        if a.limit and n >= a.limit: break
        n += 1; best = (0., None, None)
        for t in v['ocr'][:2]:
            tn = SN.norm(t).replace(' ', '')
            if len(tn) < 4: continue
            for nm in autocomplete(t, k):
                r = difflib.SequenceMatcher(None, tn, SN.norm(nm).replace(' ', '')).ratio()
                if r > best[0]: best = (r, nm, t)
        if best[0] < .66: print(i, 'no sgdb match', v['ocr'][:2], flush=True); continue
        hit = [(ai, nm) for ai, nm in SN.search(best[1]) if SN.norm(nm).replace(' ', '') == SN.norm(best[1]).replace(' ', '')] or [(ai, nm) for ai, nm in SN.search(best[1]) if difflib.SequenceMatcher(None, SN.norm(nm), SN.norm(best[1])).ratio() >= .85]
        if not hit: print(i, 'sgdb', best[1], 'but not on Steam', flush=True); v['sgdb_name'] = best[1]; continue
        v.update(name=hit[0][1], appid=hit[0][0], ratio=round(best[0], 2), via='sgdb:' + best[2], sgdb_name=best[1]); fixed += 1; print(i, '->', hit[0][1], round(best[0], 2), flush=True)
    json.dump(res, open(p, 'w', encoding='utf-8'), indent=1); print('fixed', fixed, 'of', n)
if __name__ == '__main__': main()
