"""Does title_erase._plate_hole find a flat plate behind a baked title?  python Scipts/dev/proto/plate_probe.py APPID  -> prints the hole area before / after the plate"""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.normpath(os.path.join(HERE, '..', '..')); sys.path.insert(0, SC); sys.path.insert(0, os.path.join(SC, 'dev'))
import numpy as np, live_sample as LS, vhs_scan as VS
from PIL import Image
import engine.title_erase as TE
f = LS.library()[int(sys.argv[1])]; im = Image.open(f['capsule']).convert('RGB'); W, H = im.size
bx = [tuple(int(v) for v in (a * W, b * H, c * W, d * H)) for a, b, c, d in VS.titles_norm(np.asarray(im))]
base = TE._glyph_hole(im, bx, (H, W, 3)); h = TE._plate_hole(np.asarray(im), base, bx)
print('boxes', len(bx), 'glyph hole', None if base is None else int(base.sum()), 'with plate', None if h is None else int(h.sum()))
