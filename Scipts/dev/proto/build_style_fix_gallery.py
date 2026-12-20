import os, shutil
from PIL import Image, ImageDraw

ROOT='Review/live/logo-style-compare'; os.makedirs(ROOT,exist_ok=True)
ASSETS=os.path.join(ROOT,'assets'); os.makedirs(ASSETS,exist_ok=True)
BEFORE={'777000':'Review/live/logoseparation9','910000':'Review/live/logoseparation10'}
AFTER='Review/live/logo-treatment-ab'
FAMILIES=['noir','collector','colorspine','paperprint']
IDS=[('777000',1413930),('910000',1546930)]

def source(run, aid, fam, seed):
    if run in ('after','muted'): return os.path.join(AFTER,f'{aid}_{fam}_{seed}_{run}.png')
    return os.path.join(BEFORE[run],f'{aid}_{fam}_{seed}.png')

def make_crop(src, out):
    im=Image.open(src).convert('RGB')
    im.crop((0,0,120,900)).resize((150,1125),Image.Resampling.LANCZOS).save(out)

html=['''<!doctype html><meta charset="utf-8"><title>Soundscape / Comedy spine color fix</title>
<style>body{background:#191715;color:#eee8db;font:15px/1.5 system-ui,sans-serif;margin:24px}h1{font-size:23px}h2{font-size:18px;margin-top:34px}.note{max-width:950px;color:#cbbfa5}.row{display:flex;gap:14px;align-items:flex-start;flex-wrap:wrap}figure{margin:0}figcaption{font-size:13px;color:#b7ab92;max-width:150px}img{border:1px solid #444;border-radius:4px}.tag{display:inline-block;padding:1px 5px;border-radius:3px;background:#783b14}.after{background:#14532d}.muted{background:#70541b}</style>
<h1>Logo color handling — before / candidate after</h1>
<p class="note">Same seed, capsule and family. BEFORE is the committed render. AFTER and MUTED are exact renders from the new treatment code; only the internal treatment was forced for this A/B sheet. Production Art Director odds are 80% AFTER / 20% MUTED, so AFTER remains the favored default. MUTED lowers saturation to 35% and value to 88%. It is spine-only and is not a caller control. Compare the three treatments and tell me whether that balance looks right.</p>
''']

for seed, appid in IDS:
    seed_value=int(seed); html.append(f'<h2>Soundscape VR — seed {seed}</h2><p class="note">Before and after by family. Noir changes at the final contrast stage; Colorspine uses the corrected gamma-domain ground measurement.</p><div class="row">')
    for fam in FAMILIES:
        names={kind:f'{seed}_{fam}_{kind}.png' for kind in ('before','after','muted')}
        make_crop(source(seed,636930,fam,appid),os.path.join(ASSETS,names['before']))
        make_crop(source('after',636930,fam,appid),os.path.join(ASSETS,names['after']))
        make_crop(source('muted',636930,fam,appid),os.path.join(ASSETS,names['muted']))
        html.append(f'<figure><img src="assets/{names["before"]}" width="150"><figcaption><span class="tag">BEFORE</span> {fam}</figcaption></figure>')
        html.append(f'<figure><img src="assets/{names["after"]}" width="150"><figcaption><span class="tag after">AFTER</span> {fam}</figcaption></figure>')
        html.append(f'<figure><img src="assets/{names["muted"]}" width="150"><figcaption><span class="tag muted">MUTED TEST</span> {fam}</figcaption></figure>')
    html.append('</div>')

names={kind:f'comedy_colorspine_{kind}.png' for kind in ('before','after','muted')}
make_crop(source('910000',665360,'colorspine',1575360),os.path.join(ASSETS,names['before']))
make_crop(source('after',665360,'colorspine',1575360),os.path.join(ASSETS,names['after']))
make_crop(source('muted',665360,'colorspine',1575360),os.path.join(ASSETS,names['muted']))
html.append('<h2>Comedy Night — Colorspine — seed 910000</h2><p class="note">MUTED also lowers the mic value by 12% along with saturation.</p><div class="row">')
html.append(f'<figure><img src="assets/{names["before"]}" width="200"><figcaption><span class="tag">BEFORE</span></figcaption></figure>')
html.append(f'<figure><img src="assets/{names["after"]}" width="200"><figcaption><span class="tag after">AFTER</span></figcaption></figure>')
html.append(f'<figure><img src="assets/{names["muted"]}" width="200"><figcaption><span class="tag muted">MUTED TEST</span></figcaption></figure></div>')

html.append('<p class="note" style="margin-top:30px">Diagnostic stage captures: <code>Review/live/logo-style-diagnosis/</code>. No files are committed by this gallery builder.</p>')
open(os.path.join(ROOT,'index.html'),'w',encoding='utf-8').write('\n'.join(html))
print('gallery written',os.path.join(ROOT,'index.html'))
