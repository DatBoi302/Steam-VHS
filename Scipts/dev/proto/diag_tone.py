import sys
sys.path.insert(0, 'Scipts'); sys.path.insert(0, 'Scipts/dev')
import numpy as np
import logo_engine as LG
from engine.title_erase import trim_logo
from logo_spine_sheet import logo_path

for aid in [665360, 744900, 3240220, 594650]:
    lg = LG.crisp(trim_logo(LG.load_logo(logo_path(aid))))
    sl, rot = LG.fit_spine(lg, 426, 69, force_rot=True)
    print(aid, 'fitted', sl.size, 'rot', rot)
    print('  bimodal', LG.bimodal(sl), 'mixed', LG.mixed(sl), 'light_bodied', LG.light_bodied(sl))
    try:
        print('  stats', LG._stats(sl))
    except Exception as e:
        print('  stats err', e)
    out = LG.spine_ready(sl, .9, (30, 26, 24), ground=(240, 234, 216))
    a = np.asarray(out.convert('RGBA'), np.float32)
    on = a[..., 3] > 128
    lum = (a[...,:3] * np.array([.2126,.7152,.0722], np.float32)).sum(2)
    if on.any():
        print(f'  ready ink={on.mean():.3f} ink_lum_mean={lum[on].mean():.2f} frac_lt_.5={(lum[on]<.5).mean():.2f}')
