import sys
sys.path.insert(0, 'Scipts'); sys.path.insert(0, 'Scipts/dev')
import logo_engine as LG
from engine.title_erase import trim_logo
from logo_spine_sheet import logo_path

orig = LG._stack_finish
def spy(parts, h):
    mw = min(q.width for q in parts); xw = max(q.width for q in parts)
    mh = min(q.height for q in parts)
    flag = 'REJECT@.25' if (mw < .45 * xw and mh < .25 * h) else 'ok'
    print(f'   parts={[(q.width,q.height) for q in parts]} h={h} minw_ratio={mw/xw:.2f} minh_ratio={mh/h:.2f} {flag}')
    return orig(parts, h)
LG._stack_finish = spy

for aid in [813780, 534380, 489830, 495420, 530700, 1286350, 1222680, 1806040, 594650, 2427410, 346110, 3240220, 744900, 282070, 2226800]:
    lg = LG.crisp(trim_logo(LG.load_logo(logo_path(aid))))
    print(aid, f'{lg.width}x{lg.height}')
    ln = LG.stack_line(lg)
    print('   ->', (ln.width, ln.height) if ln else None)
