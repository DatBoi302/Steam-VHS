"""Logo-spine compatibility sweep: exercise shared fit_spine across direct-fit families."""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
SC = os.path.dirname(os.path.dirname(HERE))
ROOT = os.path.dirname(SC)
sys.path.insert(0, SC); os.chdir(SC); sys.path.insert(0, os.path.dirname(HERE))
import vhs_sidecar as S, steam_meta as SM
from live_sample import library

RUN = 'logoseparation10'; SEED = 910000
IDS = [1286350, 594650, 2427410, 665360, 636930]
FAMILIES = ['frostlabel', 'noir', 'collector', 'overprint', 'colorspine', 'paperprint']
lib = library(); out_dir = os.path.join(ROOT, 'Review', 'live', RUN); os.makedirs(out_dir, exist_ok=True)
cells = []
for appid in IDS:
    if appid not in lib:
        print(appid, 'no capsule+logo', flush=True); continue
    meta = SM.get_meta(appid); f = lib[appid]; seed = appid + SEED
    for family in FAMILIES:
        out = os.path.join(out_dir, f'{appid}_{family}_{seed}.png')
        job = dict(id=str(appid), capsule=f['capsule'], assets=dict(logo=f['logo'], **({'hero': f['hero']} if f.get('hero') else {})), meta=meta, seed=seed,
                   style=dict(family=family, logo_title=True), out=out)
        result = S.run_job(job)
        if not result.get('ok'):
            print(appid, family, 'FAILED', result.get('error'), flush=True); continue
        cells.append((out, f"{meta.get('title', appid)[:26]} / {family}", f"{result['used']['family']} / {result['used']['logo']} / seed {seed}", ''))
        print(appid, family, result['used']['family'], result['used']['logo'], result['ms'], 'ms', flush=True)
json.dump(cells, open(os.path.join(out_dir, 'covers.json'), 'w'))
print('done', len(cells))
