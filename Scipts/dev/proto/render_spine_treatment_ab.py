"""Render exact AFTER vs MUTED spine-logo treatments without exposing a caller control."""
import os, sys
from dataclasses import replace
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.dirname(os.path.dirname(HERE)); ROOT = os.path.dirname(SC)
sys.path.insert(0, SC); os.chdir(SC); sys.path.insert(0, os.path.dirname(HERE))
import vhs_sidecar as S, steam_meta as SM
from live_sample import library

OUT = os.path.join(ROOT, 'Review', 'live', 'logo-treatment-ab'); os.makedirs(OUT, exist_ok=True)
CASES = [(636930,'noir',1413930),(636930,'collector',1413930),(636930,'colorspine',1413930),(636930,'paperprint',1413930),
         (636930,'noir',1546930),(636930,'collector',1546930),(636930,'colorspine',1546930),(636930,'paperprint',1546930),
         (665360,'colorspine',1575360)]
lib=library(); orig_to_style=S.to_style

def forced_to_style(auto, override):
    st=orig_to_style(auto,override)
    return replace(st,_spine_logo_treatment=FORCED)
S.to_style=forced_to_style

for aid,family,seed in CASES:
    if aid not in lib: print('NO LIBRARY ASSETS',aid); continue
    meta=SM.get_meta(aid); f=lib[aid]
    for FORCED in ('after','muted'):
        out=os.path.join(OUT,f'{aid}_{family}_{seed}_{FORCED}.png')
        job=dict(id=str(aid),capsule=f['capsule'],assets=dict(logo=f['logo'],**({'hero':f['hero']} if f.get('hero') else {})),meta=meta,seed=seed,
                 style=dict(family=family,logo_title=True),out=out)
        result=S.run_job(job)
        print(aid,family,seed,FORCED,'ok=',result.get('ok'),result.get('error'),flush=True)
print('saved to',OUT)
