"""Frozen-exe vs Python parity: render the same jobs through Build/vhs_sidecar/vhs_sidecar.exe (or --exe PATH) and through vhs_sidecar.run_job, report the max pixel diff per job.
  python exe_parity.py [--exe PATH] [--n 12]
Jobs = ref55 games (real capsule + hero + logo + metadata) x a spread of families and pool presets, so every shipped asset path (glyphs, fonts, models, resources) is exercised.
Exit 1 when any job differs by more than 1 level or fails."""
import sys, os, json, subprocess, argparse, time
from dataclasses import asdict
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
from PIL import Image
ROOT = os.path.normpath(os.path.join(HERE, '..'))
os.environ.setdefault('VHS_FILLMODEL', 'migan')      # the frozen exe ships MI-GAN only; a dev Models/ folder that also holds the optional LaMa would fill titles differently in the Python run (not a build fault)

def jobs(n, out):
    import ref55
    idx = json.load(open(os.path.join(ref55.R55, 'index.json'))); keys = ['Palia', 'TheFinals', 'Stalker2', 'DoomEternal', 'Hades', 'Portal2', 'KingdomComeDeliverance', 'DaveTheDiver', 'NoMansSky', 'Cairn', 'OuterWilds', 'Tunic']
    fams = ['poster', 'collector', 'overprint', 'arcs', 'sleeve', 'atari', 'frostlabel', 'noirpanel', 'dotmatrix', 'ribbon', 'colorspine', 'typecard']
    pools = [{}, {'band': 'pristine'}, {'band': 'poor', 'busy': [.85, 1.0], 'labels_max': 5, 'extras_mult': 2.2}, {'families': ['retro', 'euro', 'obi'], 'busy': [0, .2]}]
    out_jobs = []
    for i in range(n):
        k = keys[i % len(keys)]; meta, cap, assets = ref55.load(k, idx[k]); d = asdict(meta); d['tags'] = list(d['tags']); d['all_tags'] = list(d['all_tags'])
        cp = os.path.join(out, f'{k}_cap.png'); cap.save(cp)
        a = {}
        for nm, key in (('hero', 'hero'), ('logo', 'logo'), ('icon', 'icon'), ('studio_avatar', 'studio_avatar')):
            im = assets.get(key)
            if im is not None: p = os.path.join(out, f'{k}_{nm}.png'); im.save(p); a[nm] = p
        j = dict(id=f'{k}-{i}', capsule=cp, out=os.path.join(out, f'{{who}}_{i}.png'), seed=idx[k]['appid'] + i, meta=d, assets=a)
        if i % 3 == 0: j['style'] = {'family': fams[i % len(fams)]}
        elif i % 3 == 1: j['pool'] = pools[i % len(pools)]
        out_jobs.append(j)
    return out_jobs

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--exe', default=os.path.join(ROOT, 'Build', 'vhs_sidecar', 'vhs_sidecar.exe')); ap.add_argument('--n', type=int, default=12); a = ap.parse_args()
    out = os.path.join(ROOT, 'Build', 'rm2', 'exe_parity'); os.makedirs(out, exist_ok=True); js = jobs(a.n, out)
    ex = [dict(j, out=j['out'].replace('{who}', 'exe')) for j in js]; py = [dict(j, out=j['out'].replace('{who}', 'py')) for j in js]
    json.dump(ex, open(os.path.join(out, 'jobs_exe.json'), 'w')); t0 = time.time()
    r = subprocess.run([a.exe, '--batch', os.path.join(out, 'jobs_exe.json'), '--result', os.path.join(out, 'res_exe.json'), '--workers', '4'], capture_output=True, text=True, cwd=os.path.dirname(a.exe)); t_exe = time.time() - t0
    print('exe batch:', r.stdout.strip()[-120:], r.stderr.strip()[-200:], f'{t_exe:.1f}s')
    import vhs_sidecar as S
    res_py = [S.run_job(j) for j in py]; res_ex = json.load(open(os.path.join(out, 'res_exe.json'))); bad = 0
    for jp, rp, re_ in zip(py, res_py, res_ex):
        if not (rp['ok'] and re_['ok']): print('FAIL', jp['id'], rp.get('error'), re_.get('error')); bad += 1; continue
        A = np.asarray(Image.open(rp['out']).convert('RGB'), np.int16); B = np.asarray(Image.open(re_['out']).convert('RGB'), np.int16); d = int(np.abs(A - B).max())
        print(f"{jp['id']:28s} family {rp['style']['family']:11s} maxdiff {d:3d}  style-equal {rp['style'] == re_['style']}"); bad += d > 1 or rp['style'] != re_['style']
    print('EXE PARITY', 'OK' if not bad else f'FAIL ({bad})'); return 1 if bad else 0

if __name__ == '__main__': sys.exit(main())
