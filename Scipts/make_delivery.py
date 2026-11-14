"""Assemble Delivery/VHS-Cover-Generator/ (the hand-off bundle for the plugin agent) from the current project state.
  python make_delivery.py [--skip-exe] [--skip-examples]
Copies: Build/vhs_sidecar -> vhs/ (the frozen exe), shipped + tool source -> engine-source/, Docs/guides + handoff docs -> docs/, Resources -> data files, examples (real jobs + expected outputs rendered BY THE EXE), the skill.
Does NOT touch preview-cards/ (python make_preview_cards.py) or plugin-ready/ (hand-maintained TS / Lua)."""
import os, sys, json, shutil, subprocess, argparse, glob
from dataclasses import asdict
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
ROOT = os.path.normpath(os.path.join(HERE, '..')); D = os.environ.get('VHS_DELIVERY_DIR') or os.path.join(ROOT, 'Delivery', 'VHS-Cover-Generator')
EXE_DIR = os.path.join(ROOT, 'Build', 'vhs_sidecar')

def sync_dir(src, dst, ignore=None):
    if os.path.exists(dst): shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=ignore)

def engine_source():
    dst = os.path.join(D, 'engine-source')
    sync_dir(os.path.join(ROOT, 'Scipts'), dst, ignore=shutil.ignore_patterns('__pycache__', '_archive', '*.pyc', '*.log'))
    for n in ('Assets',):
        sync_dir(os.path.join(ROOT, n), os.path.join(dst, '..', 'engine-assets'))                       # glyph pool + steam mark (the exe ships its own copy under vhs/assets)

def examples():
    ex = os.path.join(D, 'examples'); sync_dir(ex, ex) if False else None
    if os.path.exists(ex): shutil.rmtree(ex)
    os.makedirs(os.path.join(ex, 'assets')); os.makedirs(os.path.join(ex, 'jobs')); os.makedirs(os.path.join(ex, 'expected'))
    import ref55, card_games
    idx = json.load(open(os.path.join(ref55.R55, 'index.json'))); games = {}
    for k in ('Palia', 'TheFinals', 'Cairn', 'Stalker2'):
        meta, cap, assets = ref55.load(k, idx[k]); d = asdict(meta); d['tags'] = list(d['tags']); d['all_tags'] = list(d['all_tags']); g = os.path.join(ex, 'assets', k); os.makedirs(g)
        cap.save(os.path.join(g, 'capsule.png')); a = {}
        for nm in ('hero', 'logo', 'icon', 'studio_avatar'):
            im = assets.get(nm)
            if im is not None and not (nm == 'hero' and k in ('Cairn', 'Stalker2')) and not (nm in ('logo',) and k == 'Cairn'):
                p = f'{nm}.jpg' if nm in ('hero', 'studio_avatar', 'icon') else f'{nm}.png'
                if p.endswith('.jpg'): im.convert('RGB').thumbnail((1600, 900)) if False else None
                im2 = im.copy()
                if nm == 'hero': im2.thumbnail((1600, 700))
                im2.save(os.path.join(g, p), quality=90) if p.endswith('.jpg') else im2.save(os.path.join(g, p)); a[nm] = f'{{{{BUNDLE}}}}/examples/assets/{k}/{p}'
        json.dump(d, open(os.path.join(g, 'meta.json'), 'w'), indent=1); games[k] = (d, a, idx[k]['appid'])
    B = '{{BUNDLE}}'; O = B + '/examples/out'
    def job(k, jid, out, **kw): d, a, appid = games[k]; return dict(id=jid, capsule=f'{B}/examples/assets/{k}/capsule.png', out=f'{O}/{out}', seed=appid, meta=d, **kw)
    J = {
        '01-minimal': job('Cairn', 'minimal', '01-minimal.png', style='auto'),
        '02-with-assets': job('Palia', 'with-assets', '02-with-assets.png', assets=games['Palia'][1], style='auto'),
        '03-pinned-style': job('TheFinals', 'pinned', '03-pinned-style.png', assets=games['TheFinals'][1], style={'family': 'arcs', 'profile': 'rental', 'wear': 0.7, 'labels': []}),
        '04-preset-pool': job('Stalker2', 'preset', '04-preset-pool.png', pool={'band': 'poor', 'families': ['collector', 'rental', 'poster', 'wrap', 'colorspine', 'overprint', 'tsrposter'], 'busy': [0.85, 1.0], 'labels_max': 5, 'extras_mult': 2.2}, style='auto'),
        '05-gallery-variants': job('Palia', 'gallery', '05-gallery.png', assets=games['Palia'][1], variants=6, pool={'band': 'pristine'}, style='auto'),
        '06-data-toggles': job('TheFinals', 'toggles', '06-data-toggles.png', assets=games['TheFinals'][1], meta_use=['year', 'tags'], style={'family': 'collector'}),
    }
    for n, j in J.items(): json.dump(j, open(os.path.join(ex, 'jobs', n + '.json'), 'w'), indent=1)
    json.dump([J[n] for n in J if n != '05-gallery-variants'] + [J['05-gallery-variants']], open(os.path.join(ex, 'jobs', 'batch-all.json'), 'w'), indent=1)
    open(os.path.join(ex, 'run_examples.ps1'), 'w', encoding='utf-8').write(RUN_PS1)
    open(os.path.join(ex, 'README.md'), 'w', encoding='utf-8').write(EX_README)
    # render the expected outputs through the exe itself (paths substituted into a temp copy)
    bundle = D.replace('\\', '/'); tmp = os.path.join(ex, '_batch.json'); txt = open(os.path.join(ex, 'jobs', 'batch-all.json'), encoding='utf-8').read().replace('{{BUNDLE}}', bundle).replace(f'{bundle}/examples/out', f'{bundle}/examples/expected')
    open(tmp, 'w', encoding='utf-8').write(txt); exe = os.path.join(D, 'vhs', 'vhs_sidecar.exe')
    r = subprocess.run([exe, '--batch', tmp, '--result', os.path.join(ex, 'expected', 'results.json')], capture_output=True, text=True, cwd=os.path.dirname(exe)); print('examples:', r.stdout.strip()); os.remove(tmp)

RUN_PS1 = r'''# Renders every example job through the bundled exe into examples/out and compares with examples/expected (pixel max-diff; expect 0 on the same engine version).
# Run from anywhere:  pwsh <bundle>/examples/run_examples.ps1
$bundle = (Resolve-Path "$PSScriptRoot/..").Path -replace '\\','/'
$exe = "$bundle/vhs/vhs_sidecar.exe"; New-Item -ItemType Directory -Force "$PSScriptRoot/out" | Out-Null
$txt = (Get-Content "$PSScriptRoot/jobs/batch-all.json" -Raw) -replace '\{\{BUNDLE\}\}', $bundle
$tmp = "$PSScriptRoot/out/_batch.json"; Set-Content $tmp $txt -Encoding utf8
& $exe --batch $tmp --result "$PSScriptRoot/out/results.json" --progress "$PSScriptRoot/out/progress.json"
Get-Content "$PSScriptRoot/out/results.json" | ConvertFrom-Json | ForEach-Object { "{0,-14} ok={1} {2} ms" -f $_.id, $_.ok, $_.ms }
Add-Type -AssemblyName System.Drawing
Get-ChildItem "$PSScriptRoot/expected/*.png" | ForEach-Object {
  $o = "$PSScriptRoot/out/$($_.Name)"; if (-not (Test-Path $o)) { "MISSING $($_.Name)"; return }
  $a = [System.Drawing.Bitmap]::FromFile($_.FullName); $b = [System.Drawing.Bitmap]::FromFile($o); $m = 0
  for ($y = 0; $y -lt $a.Height; $y += 3) { for ($x = 0; $x -lt $a.Width; $x += 3) { $p = $a.GetPixel($x,$y); $q = $b.GetPixel($x,$y); $d = [Math]::Max([Math]::Abs($p.R-$q.R), [Math]::Max([Math]::Abs($p.G-$q.G), [Math]::Abs($p.B-$q.B))); if ($d -gt $m) { $m = $d } } }
  $a.Dispose(); $b.Dispose(); "{0,-28} sampled maxdiff {1}" -f $_.Name, $m }
'''
EX_README = '''# Examples (rendered by the bundled v2 exe)
`jobs/*.json` are job files with a `{{BUNDLE}}` placeholder (replace with this bundle's absolute path, forward slashes); `assets/<game>/` hold the capsule, metadata and (where the game has them) hero / logo / icon / studio avatar. `expected/` = what the exe renders for them (same engine version => identical pixels). `pwsh run_examples.ps1` runs the whole thing and diffs.

| Job | Shows |
|---|---|
| `01-minimal` | the smallest valid job: capsule + meta, `style: "auto"` (Cairn, no logo / hero) |
| `02-with-assets` | `assets` (hero / logo / icon / studio avatar) given: real logo print, title-free hero (Palia) |
| `03-pinned-style` | partial `style` pin: family + wear fixed, everything else art-directed |
| `04-preset-pool` | what the UI's presets send: `pool` = {wear band, style group, busy level} (Poor + Retail Classic + Loaded) |
| `05-gallery-variants` | `variants: 6` -> `05-gallery_v1.png` ... `_v6.png` (seeds seed..seed+5), Pristine band |
| `06-data-toggles` | `meta_use`: only year + tags printed; pinned `collector` |
`batch-all.json` = all of them in ONE `--batch` call (the way the plugin should run a gallery).
'''

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--skip-exe', action='store_true'); ap.add_argument('--skip-examples', action='store_true'); a = ap.parse_args()
    os.makedirs(D, exist_ok=True)
    if not a.skip_exe: sync_dir(EXE_DIR, os.path.join(D, 'vhs')); print('exe ->', os.path.join(D, 'vhs'))
    engine_source(); print('engine-source done')
    for f in ('taglines.json', 'presets.json'): shutil.copy(os.path.join(ROOT, 'Resources', f), os.path.join(D, f))
    sync_dir(os.path.join(ROOT, 'Resources', 'studios'), os.path.join(D, 'studios'))
    sys.argv = ['x']; import vhs_sidecar as S, presets as PR
    json.dump(S.options(), open(os.path.join(D, 'docs', 'options.sample.json'), 'w'), indent=1); json.dump(S.options()['presets'], open(os.path.join(D, 'docs', 'presets.catalogue.json'), 'w'), indent=1)
    if not a.skip_examples: examples()

if __name__ == '__main__': main()
