import os
import shutil
from PIL import Image

ROOT = 'Review/live/logo-compare'
CROPS = os.path.join(ROOT, 'feedback-crops')
os.makedirs(CROPS, exist_ok=True)
SEED1 = 777000

def crop(src, dst):
    im = Image.open(src).convert('RGB')
    im.crop((0, 0, 120, 900)).resize((200, 1500), Image.LANCZOS).save(dst)
    return dst

def old(aid):
    return f'Review/live/logoseparation5/{aid}_{aid + SEED1}.png'

def current(aid):
    return f'Review/live/logoseparation11/{aid}_{aid + SEED1}.png'

pairs = [
    ('BPM: BULLETS PER MINUTE', 1286350,
     'Feedback fix: no longer falls back to the short whole logo. The narrow orphan frame arc is discarded while the BPM mark and tagline remain separate; the printed stack uses ~328px of the label length (was ~230px in round 7), with no detached chevron column.'),
    ('S.T.A.L.K.E.R. 2', 2427410,
     'Accessory capsule is removed from the spine; STALKER + SHADOW OF CHERNOBYL remain large and readable.'),
    ('Hunt: Showdown', 594650,
     'The illegible SHOWDOWN stencil and 1896 smudge no longer compete with HUNT. The focused HUNT treatment was your clear preference.'),
    ('Skyrim', 489830,
     'This remains effectively 1:1; both versions already looked perfect.'),
    ('Need for Speed Heat (unchanged control)', 1222680,
     'The working DELUXE EDITION / NFS / Heat stack stays unchanged. No keyword-based reordering was added: suffix words such as “Deluxe” and “Complete” are ambiguous without reliable logo structure.'),
    ('Comedy Night (your updated choice)', 665360,
     'Previous: whole rotated logo, tiny. Current: sparsely connected mic/title lockup is sliced through and laid out as columns. The source mic stem is severed, but the leftover piece is small; COMEDY and NIGHT are now both visible at spine size.'),
    ('Soundscape VR (stays whole)', 636930,
     'The ring remains intact as a tiny whole logo. Its denser row cannot pass the connector-slice gate, avoiding the broken arc artifact shown in the previous gallery.'),
]

html = ['''<!doctype html><meta charset="utf-8"><title>Spine separation — owner feedback pass</title>
<style>
body{background:#191715;color:#e8e2d4;font:15px/1.5 system-ui,sans-serif;margin:26px}h1{font-size:23px}h2{font-size:18px;margin:36px 0 6px}.note{max-width:920px;color:#cbbfa5}.row{display:flex;gap:22px;align-items:flex-start;flex-wrap:wrap}figure{margin:0}figcaption{font-size:13px;color:#b7ab92;max-width:300px}img{border:1px solid #444;border-radius:4px;background:#282522}.tag{display:inline-block;background:#7a3b12;color:white;border-radius:3px;padding:1px 7px;font-size:12px;margin-right:5px}.after{background:#14532d}.panel{margin-top:42px;padding-top:12px;border-top:1px solid #514b43}
</style>
<h1>Spine-logo changes after your feedback</h1>
<p class="note">Before is round-2 (same game seed); after is the latest shared engine code. All primary comparisons use real full-cover renders, cropped to the actual spine. Your feedback led to two changes: BPM regains length/readability without the orphan chevron, and Comedy Night uses the slice-through you preferred. Soundscape stays whole because the slice demonstrably breaks its ring.</p>
''']
for title, aid, note in pairs[:5]:
    b = crop(old(aid), os.path.join(CROPS, f'{aid}_before.png'))
    a = crop(current(aid), os.path.join(CROPS, f'{aid}_after.png'))
    html.append(f'<h2>{title}</h2><p class="note">{note}</p><div class="row">')
    html.append(f'<figure><img src="feedback-crops/{aid}_before.png" width="200"><figcaption><span class="tag">BEFORE</span>round-2 render</figcaption></figure>')
    html.append(f'<figure><img src="feedback-crops/{aid}_after.png" width="200"><figcaption><span class="tag after">AFTER</span>latest frostlabel render</figcaption></figure></div>')

for title, aid, note in pairs[5:]:
    b = crop(old(aid), os.path.join(CROPS, f'{aid}_before.png'))
    a = crop(current(aid), os.path.join(CROPS, f'{aid}_after.png'))
    html.append(f'<h2 class="panel">{title}</h2><p class="note">{note}</p><div class="row">')
    html.append(f'<figure><img src="feedback-crops/{aid}_before.png" width="200"><figcaption><span class="tag">BEFORE</span>round-2 whole-logo result</figcaption></figure>')
    html.append(f'<figure><img src="feedback-crops/{aid}_after.png" width="200"><figcaption><span class="tag after">AFTER</span>latest real render</figcaption></figure></div>')

# Family sheets are copied into this gallery's own asset directory below.
for run, seed, label in [('logoseparation9',777000,'777000'),('logoseparation10',910000,'910000')]:
    for aid, name in [(1286350,'BPM'),(594650,'Hunt'),(2427410,'STALKER'),(665360,'Comedy Night'),(636930,'Soundscape VR')]:
        src = os.path.join('Review','live',run,'contact',f'{aid}.png')
        rel_dir = os.path.join('family-contact',label); os.makedirs(os.path.join(CROPS,rel_dir),exist_ok=True)
        shutil.copyfile(src,os.path.join(CROPS,rel_dir,f'{aid}.png'))
    if seed == 777000:
        html.append('<h2 class="panel">Same logic across spine families</h2><p class="note">Each contact sheet shows the same logo and seed through six family builders: frostlabel, noir, collector, overprint, colorspine, paperprint. Real-logo paths are exercised in frostlabel/noir/collector/paperprint for these cases; overprint/colorspine correctly keep typeset titles where their builder requests those. Full covers remain under <code>Review/live/logoseparation9/</code> and <code>logoseparation10/</code>.</p>')
    else:
        html.append('<h2 class="panel">Repeat seed — family compatibility check</h2><p class="note">Same five logos, second seed, same six families. This checks that the result is not a one-cover layout accident.</p>')
    for aid, name in [(1286350,'BPM'),(594650,'Hunt'),(2427410,'STALKER'),(665360,'Comedy Night'),(636930,'Soundscape VR')]:
        html.append(f'<h2>{name} — seed {label}</h2><figure><img src="feedback-crops/family-contact/{label}/{aid}.png" width="840"><figcaption>Same six family builders, seed {label}.</figcaption></figure>')

html.append('<h2 class="panel">Title-retention guards</h2><p class="note">These remain protected: the rule does not drop one line of a two-line title.</p><div class="row">')
for aid, label in [(1566160,'Operation Harsh Doorstop — both title lines kept'),(1531430,'Paragon: The Overprime — both title lines kept')]:
    src=f'Review/live/logoseparation8/{aid}_{aid+777000}.png'
    p=crop(src,os.path.join(CROPS,f'{aid}_guard.png'))
    html.append(f'<figure><img src="feedback-crops/{aid}_guard.png" width="200"><figcaption>{label}</figcaption></figure>')
html.append('</div><p class="note panel">Latest source change is uncommitted. No new model was needed: the fixes are deterministic logo-layout rules, not a perception task. The engine remains optional-model safe.</p>')
open(os.path.join(ROOT,'feedback.html'),'w',encoding='utf-8').write('\n'.join(html))
print('gallery written:',os.path.join(ROOT,'feedback.html'))
