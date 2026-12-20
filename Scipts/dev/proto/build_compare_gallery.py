import os
from PIL import Image

ROOT = 'Review/live/logo-compare'
CROPS = os.path.join(ROOT, 'crops')
os.makedirs(CROPS, exist_ok=True)
SEED = 777000

def crop(src, dst):
    im = Image.open(src).convert('RGB')
    c = im.crop((0, 80, 135, 820)).resize((270, 1480), Image.LANCZOS)
    c.save(dst)
    return dst

def cover(run, aid):
    return f'Review/live/{run}/{aid}_{aid + SEED}.png'

pairs = [
    ('BPM: BULLETS PER MINUTE', 1286350, 'logoseparation5', 'logoseparation7',
     'Before: the diamond frame split into stray chevron columns above/below the letters. '
     'After: fragment guard rejects that cut; the diamond + BPM + tagline print intact, rotated whole.'),
    ('S.T.A.L.K.E.R. 2', 2427410, 'logoseparation5', 'logoseparation7',
     'Before: ENHANCED EDITION box shrank to an unreadable grey capsule. '
     'After: that accessory row is dropped from the spine (it still shows on the front cover); STALKER + SHADOW OF CHERNOBYL print large and clean.'),
    ('Hunt: Showdown', 594650, 'logoseparation5', 'logoseparation7',
     'Before: SHOWDOWN stencil fragmented and the 1896 box printed as a black smudge. '
     'After: both accessory rows dropped from the spine; HUNT prints large and clean.'),
    ('Skyrim', 489830, 'logoseparation5', 'logoseparation7',
     'Before: whole logo rotated (letters to one side, short). '
     'After: a 3px sliver part is dropped, the stack passes the fit gate, and SKYRIM fills the label length.'),
    ('Need for Speed Heat (control — unchanged)', 1222680, 'logoseparation5', 'logoseparation6',
     'Control: DELUXE EDITION / NFS / Heat. Identical before and after — the fixes did not touch working stacks.'),
]

html = []
html.append('''<!doctype html><meta charset="utf-8"><title>Spine logo separation — before / after</title>
<style>
body{background:#191715;color:#e8e2d4;font-family:system-ui,sans-serif;margin:24px}
h1{font-size:22px} h2{font-size:17px;margin-top:36px} p.note{max-width:900px;color:#cbbfa5;line-height:1.45}
.row{display:flex;gap:18px;flex-wrap:wrap}
figure{margin:0} figcaption{font-size:13px;color:#b7ab92;margin-top:6px;max-width:270px}
img{border:1px solid #444;border-radius:4px}
.tag{display:inline-block;background:#7a3b12;color:#fff;border-radius:3px;padding:1px 7px;font-size:12px;margin-right:6px}
.alt-tag{background:#14532d}
</style>
<h1>Spine logo separation — before / after (frostlabel, real Steam library games)</h1>
<p class="note">Left = census round-2 renders (before this session's final fixes). Right = current code. Same seed per game. Your two decisions from earlier today are implemented below: accessory rows that print as blobs are dropped from the spine only, and unbreakable lockups keep the small whole logo. The Comedy Night / Soundscape section further down shows the slice-through alternate you declined, simulated honestly so you can compare.</p>
''')

for title, aid, before_run, after_run, note in pairs:
    b = crop(cover(before_run, aid), os.path.join(CROPS, f'{aid}_before.png'))
    a = crop(cover(after_run, aid), os.path.join(CROPS, f'{aid}_after.png'))
    html.append(f'<h2>{title}</h2><p class="note">{note}</p><div class="row">')
    html.append(f'<figure><img src="crops/{aid}_before.png" width="270"><figcaption><span class="tag">BEFORE</span>round-2 render</figcaption></figure>')
    html.append(f'<figure><img src="crops/{aid}_after.png" width="270"><figcaption><span class="tag">AFTER</span>current code</figcaption></figure></div>')

html.append('<h2 style="margin-top:48px">The choice you made without seeing it: Comedy Night (and Soundscape VR)</h2>')
html.append('<p class="note">You chose <b>accept the tiny whole logo</b> over slicing through the connecting element. Here is what each choice actually looks like at spine size. The right-hand images are a <b>simulation of the slice-through alternate</b>: a rectangle slice forced at the sparsest row through the mic / ring, then the same stacking + spine-fit maths, printed on a cream label. They are labelled as simulations; the left images are real frostlabel renders.</p>')

for aid, label, note_cur, note_alt in [
    (665360, 'Comedy Night',
     'Mic spans both text rows, so glyphs cannot separate. Current shipped result: whole logo rotated — at real spine size it is a 52px-long stub; NIGHT and the mic read, white COMEDY is effectively invisible.',
     'Alternate (simulated): slice forced between COMEDY and NIGHT. COMEDY (darkened to grey by the spine tone pass) and NIGHT print large and the mic head survives — but the mic stand is severed (small stub at the left edge) and the cut lands below the mic head partly by luck. Soundscape below shows the same rule applied where the luck does not hold.'),
    (636930, 'Soundscape VR',
     'Ring connects through the word. Current shipped result: whole logo rotated, small but intact — ring emblem and word still recognisable as one mark.',
     'Alternate (simulated): slice forced through the ring. The ring breaks into two arc fragments separated down the spine and the word fragments over the arcs. This is the class-wide risk of slicing through picture elements (cf. BPM chevrons in the first pair).'),
]:
    cur = crop(cover('logoseparation5', aid), os.path.join(CROPS, f'{aid}_current.png'))
    html.append(f'<h2>{label}</h2><p class="note"><b>Current (accepted):</b> {note_cur}</p><p class="note"><b>Alternate slice-through (simulated):</b> {note_alt}</p><div class="row">')
    html.append(f'<figure><img src="crops/{aid}_current.png" width="270"><figcaption><span class="tag">CURRENT</span>tiny whole logo (real render)</figcaption></figure>')
    html.append(f'<figure><img src="alt/{aid}_{"comedy" if aid==665360 else "soundscape"}_alt.png" width="270"><figcaption><span class="tag alt-tag">ALTERNATE</span>slice-through simulation</figcaption></figure></div>')

html.append('<h2 style="margin-top:48px">Guards verified: title rows are never dropped</h2>')
html.append('<p class="note">The blob-drop rule has two safety guards (never drop the widest part; never drop one of a sibling pair). These two games initially tripped the rule and are protected by the guards — full titles print:</p><div class="row">')
for aid, seed_off, label in [(1566160, 777000, 'Operation Harsh Doorstop — OPERATION / HARSH DOORSTOP both kept'), (1531430, 777000, 'Paragon: The Overprime — PARAGON / THE OVERPRIME both kept')]:
    p = crop(cover('logoseparation8', aid), os.path.join(CROPS, f'{aid}_guard.png'))
    html.append(f'<figure><img src="crops/{aid}_guard.png" width="270"><figcaption>{label}</figcaption></figure></div>')

html.append('<p class="note" style="margin-top:36px">Full-size covers: <code>Review/live/logoseparation5/</code> (before), <code>logoseparation6/7/8</code> (after). Census data: <code>Review/live/logo_scan/logos.csv</code>.</p>')
open(os.path.join(ROOT, 'index.html'), 'w', encoding='utf-8').write('\n'.join(html))
print('gallery written:', os.path.join(ROOT, 'index.html'))
