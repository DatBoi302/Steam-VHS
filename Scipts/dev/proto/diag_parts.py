import sys
sys.path.insert(0, 'Scipts'); sys.path.insert(0, 'Scipts/dev')
import numpy as np, cv2
import logo_engine as LG
from engine.title_erase import trim_logo
from logo_spine_sheet import logo_path

orig_finish = LG._stack_finish
def spy(parts, h):
    print('   stack_finish parts:', [(q.width, q.height) for q in parts], 'logo_h=', h)
    return orig_finish(parts, h)
LG._stack_finish = spy

orig_cluster = LG._cluster_parts
def cspy(logo):
    r = orig_cluster(logo)
    print('   cluster:', [(q.width, q.height) for q in r] if r else None)
    return r
LG._cluster_parts = cspy

IDS = [1058370, 1286350, 2226800, 2427410, 282070, 3240220, 346110, 594650, 636930, 665360, 744900, 1222680, 1806040]
for aid in IDS:
    p = logo_path(aid)
    lg = LG.crisp(trim_logo(LG.load_logo(p)))
    print(aid, f'{lg.width}x{lg.height}')
    ln = LG.stack_line(lg)
    print('   ->', (ln.width, ln.height) if ln else None)
