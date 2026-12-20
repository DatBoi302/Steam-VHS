"""frostlabel + logo_title-pinned renders for the logo-separation census (owner 2026-12-15): same library walk as live_sample, style family/logo pinned so the spine always prints the real logo"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.dirname(os.path.dirname(HERE)); ROOT = os.path.dirname(SC); sys.path.insert(0, SC); os.chdir(SC); sys.path.insert(0, os.path.dirname(HERE))
import vhs_sidecar as S, steam_meta as SM
from live_sample import library

RUN = 'logoseparation5'; SEED = 777000
ids = [495420,594650,2427410,813780,346110,1222680,2226800,282070,1806040,530700,1286350,3240220,636930,1058370,744900,665360,534380,489830]
lib = library(); out_dir = os.path.join(ROOT, 'Review', 'live', RUN); os.makedirs(out_dir, exist_ok=True); cells = []
for appid in ids:
    if appid not in lib: print(appid, 'no capsule+logo'); continue
    meta = SM.get_meta(appid); f = lib[appid]; seed = appid + SEED; out = os.path.join(out_dir, f'{appid}_{seed}.png')
    job = dict(id=str(appid), capsule=f['capsule'], assets=dict(logo=f['logo'], **({'hero': f['hero']} if f.get('hero') else {})), meta=meta, seed=seed,
               style=dict(family='frostlabel', logo_title=True), out=out)
    r = S.run_job(job)
    if not r.get('ok'): print(appid, 'FAILED', r.get('error')); continue
    cells.append((out, f"{meta.get('title', appid)[:26]}", f"{r['used']['family']} / {r['used']['logo']} / seed {seed}", ''))
    print(appid, meta.get('title'), r['used']['family'], r['used']['logo'], r['ms'], 'ms', flush=True)
json.dump(cells, open(os.path.join(out_dir, 'covers.json'), 'w'))
print('done', len(cells))
