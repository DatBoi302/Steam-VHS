"""Probe: where does the text detector put small near-square text (a baked PEGI / ESRB age-rating box)?  python Scipts/dev/proto/rating_probe.py [APPID ...]   (no ids: a spread of the library)
Prints every small box (height 2..8% of H, aspect .7..2.4) with its position, and what vhs_scan.baked_rating() says. Used to tune LT17 (no added rating marks when the art carries its own)."""
import os, sys, random
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.normpath(os.path.join(HERE, '..', '..')); sys.path.insert(0, SC); sys.path.insert(0, os.path.join(SC, 'dev'))
os.chdir(SC)
import numpy as np
from PIL import Image
import live_sample as LS, vhs_scan as VS
lib = LS.library(); ids = [int(a) for a in sys.argv[1:]] or random.Random(7).sample(sorted(lib), 40)
for i in ids:
    if i not in lib: continue
    im = np.array(Image.open(lib[i]['capsule']).convert('RGB').resize((600, 900))); bs = VS.text_boxes(im)
    sm = [(int(b[0]), int(b[1]), int(b[2]), int(b[3])) for b in bs if .02 * 900 <= b[3] - b[1] <= .08 * 900 and .7 <= (b[2] - b[0]) / max(1, b[3] - b[1]) <= 2.4]
    print(i, 'BAKED' if VS.baked_rating(im) else '-', sm[:6], flush=True)
