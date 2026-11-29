"""Paint a capsule's baked titles out with a chosen hole limit and save before / after.  python Scipts/dev/proto/erase_probe.py APPID [max_hole=.21]  -> Review/inspect/erase_<appid>.png"""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.normpath(os.path.join(HERE, '..', '..')); ROOT = os.path.normpath(os.path.join(SC, '..')); sys.path.insert(0, SC); sys.path.insert(0, os.path.join(SC, 'dev'))
import numpy as np, live_sample as LS, vhs_scan as VS
from PIL import Image
import engine.title_erase as TE
a = int(sys.argv[1]); mh = float(sys.argv[2]) if len(sys.argv) > 2 else .21
f = LS.library()[a]; im = Image.open(f['capsule']).convert('RGB'); W, H = im.size
bx = [tuple(int(v) for v in (x0 * W, y0 * H, x1 * W, y1 * H)) for x0, y0, x1, y1 in VS.titles_norm(np.asarray(im))]
res = TE.inpaint_baked(im, bx, max_hole=mh); print('erased' if res is not None else 'refused')
sh = Image.new('RGB', (W * 2 + 10, H), (90, 90, 90)); sh.paste(im, (0, 0))
if res is not None: sh.paste(res, (W + 10, 0))
out = os.path.join(ROOT, 'Review', 'inspect', f'erase_{a}.png'); sh.resize((sh.width * 2, sh.height * 2)).save(out); print(out)
