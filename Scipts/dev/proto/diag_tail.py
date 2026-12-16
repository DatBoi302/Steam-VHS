"""ink luminance percentiles before/after spine_ready on a cream ground"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, SC); sys.path.insert(0, os.path.dirname(HERE))
import numpy as np
import logo_engine as LG
from engine.title_erase import trim_logo
from logo_spine_sheet import logo_path


def pct(im):
    a = np.asarray(im.convert('RGBA'), np.float32)
    op = a[..., 3] > 200
    if op.sum() < 50: return None
    L = (a[..., :3] @ np.array([.2126, .7152, .0722], np.float32))[op] / 255
    return [round(float(x), 2) for x in np.percentile(L, (50, 85, 95))]


for aid in sys.argv[1:]:
    lg = trim_logo(LG.load_logo(logo_path(aid)))
    sl, rot = LG.fit_spine(LG.crisp(lg), 520, 91, force_rot=True)
    out = LG.spine_ready(sl, .9, (30, 26, 24), ground=(240, 234, 216))
    print(aid, 'fit', sl.size, 'pct', pct(sl), '-> ready', out.size, 'pct', pct(out),
          'lum', round(LG.logo_stats(out)['lum'], 2), 'sat', round(LG.logo_stats(out)['sat'], 2), 'plates', LG.PLATES[0])
