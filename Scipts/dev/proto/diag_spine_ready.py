"""why does spine_ready leave this logo pale on a cream spine? (Dead Frontier 2, census 2026-12-15)"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.dirname(os.path.dirname(HERE)); ROOT = os.path.dirname(SC); sys.path.insert(0, SC); sys.path.insert(0, os.path.dirname(HERE))
import numpy as np
import logo_engine as LG
from engine.title_erase import trim_logo
from logo_spine_sheet import logo_path

for aid in sys.argv[1:]:
    lg = trim_logo(LG.load_logo(logo_path(aid)))
    sl, rot = LG.fit_spine(LG.crisp(lg), 520, 91, force_rot=True)
    st = LG.logo_stats(sl)
    print(f"\n== {aid} sl {sl.width}x{sl.height} rot={rot} stats={ {k: round(v,3) for k,v in st.items()} } mixed={LG.mixed(sl)} bimodal={LG.bimodal(sl)} light_bodied={LG.light_bodied(sl)} has_slab={LG.has_slab(sl)} legible@.9/.24={LG.legible(sl, .9, .24)}")
    out = LG.spine_ready(sl, .9, (30, 26, 24), ground=(240, 234, 216))
    st2 = LG.logo_stats(out); print(f" spine_ready -> {out.width}x{out.height} stats={ {k: round(v,3) for k,v in st2.items()} } plates={LG.PLATES[0]}")
    out.save(os.path.join(ROOT, 'Review', 'live', 'logo_scan', f'spineready_{aid}.png'))
