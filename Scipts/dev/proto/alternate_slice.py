import sys, os
sys.path.insert(0, 'Scipts'); sys.path.insert(0, 'Scipts/dev')
import numpy as np
from PIL import Image, ImageDraw
import logo_engine as LG
from engine.title_erase import trim_logo
from logo_spine_sheet import logo_path

OUT = 'Review/live/logo-compare/alt'
os.makedirs(OUT, exist_ok=True)

for aid, name in [(665360, 'comedy'), (636930, 'soundscape')]:
    lg = LG.crisp(trim_logo(LG.load_logo(logo_path(aid))))
    a = np.asarray(lg.split()[3], np.float32) / 255; h, w = a.shape
    prof = np.convolve((a > .5).mean(1), np.ones(5) / 5, 'same')
    lo, hi = int(.35 * h), int(.7 * h)
    cut = lo + int(np.argmin(prof[lo:hi]))
    print(aid, name, f'{w}x{h}', 'cut at', cut, f'({cut/h:.2f}h)', 'prof', round(float(prof[cut]), 3))
    parts = []
    for bx in ((0, 0, w, cut), (0, cut, w, h)):
        p = lg.crop(bx)
        bb = p.split()[3].point(lambda v: 255 if v > 24 else 0).getbbox()
        parts.append(p.crop(bb))
    print('  slice parts:', [(q.width, q.height) for q in parts])
    line = LG._stack_finish(parts, h)
    if line is None:
        print('  stack_finish rejected; using raw side-by-side')
        gap = int(.07 * max(q.height for q in parts)); H = max(q.height for q in parts)
        line = Image.new('RGBA', (sum(q.width for q in parts) + gap, H), (0, 0, 0, 0))
        line.alpha_composite(parts[0], (0, (H - parts[0].height) // 2))
        line.alpha_composite(parts[1], (parts[0].width + gap, (H - parts[1].height) // 2))
    sl, rot = LG.fit_spine(line, 426, 69, force_rot=True)
    print('  fitted spine logo:', sl.size, 'rot', rot)
    sl = LG.spine_ready(sl, .9, (30, 26, 24), ground=(240, 234, 216))
    # present at 2x on a spine-like strip: dark spine, cream paper label
    W2, H2 = 270, 1480
    canvas = Image.new('RGB', (W2, H2), (52, 48, 44))
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle([58, 120, W2 - 58, H2 - 120], 12, fill=(240, 234, 216))
    for yy in range(240, H2 - 200, 52):
        d.line([74, yy, W2 - 74, yy], fill=(214, 206, 188), width=2)
    big = sl.resize((sl.width * 2, sl.height * 2), Image.LANCZOS)
    canvas.paste(big, (W2 // 2 - big.width // 2, H2 // 2 - big.height // 2), big)
    canvas.save(os.path.join(OUT, f'{aid}_{name}_alt.png'))
    print('  saved', os.path.join(OUT, f'{aid}_{name}_alt.png'))
print('done')
