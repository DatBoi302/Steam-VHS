import sys
sys.path.insert(0, 'Scipts'); sys.path.insert(0, 'Scipts/dev')
import numpy as np
import logo_engine as LG
from engine.title_erase import trim_logo
from logo_spine_sheet import logo_path

IDS = [1058370, 1222680, 1286350, 1806040, 2226800, 2427410, 282070, 3240220,
       346110, 489830, 495420, 530700, 534380, 594650, 636930, 665360, 744900, 813780]
for aid in IDS:
    p = logo_path(aid)
    if not p:
        print(aid, 'NO LOGO'); continue
    lg = LG.crisp(trim_logo(LG.load_logo(p)))
    ln = LG.stack_line(lg)
    if ln is None:
        print(aid, f'whole {lg.width}x{lg.height} aspect={lg.width/lg.height:.2f} stack=None')
        continue
    print(aid, f'whole {lg.width}x{lg.height} -> line {ln.width}x{ln.height} aspect={ln.width/ln.height:.2f}')
