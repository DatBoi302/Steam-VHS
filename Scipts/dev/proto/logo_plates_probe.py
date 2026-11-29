"""What does LG.plates() keep of a logo?  python Scipts/dev/proto/logo_plates_probe.py APPID -> Review/inspect/logo_plates_<appid>.png (left: raw alpha, right: plates() alpha)"""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.normpath(os.path.join(HERE, '..', '..')); ROOT = os.path.normpath(os.path.join(SC, '..')); sys.path.insert(0, SC); sys.path.insert(0, os.path.join(SC, 'dev'))
import numpy as np, live_sample as LS, logo_engine as LG
from PIL import Image
a = int(sys.argv[1]); f = LS.library()[a]; lg = Image.open(f['logo']).convert('RGBA'); st = LG.logo_stats(lg); print(a, lg.size, {k: round(float(v), 2) for k, v in st.items() if isinstance(v, (int, float, np.floating))})
pl = LG.plates(lg); W, H = lg.size; sh = Image.new('RGB', (W * 2 + 10, H), (90, 90, 90))
for i, im in enumerate((lg, pl)):
    bg = Image.new('RGBA', im.size, (40, 40, 40, 255)); bg.alpha_composite(im.convert('RGBA')); sh.paste(bg.convert('RGB'), (i * (W + 10), 0))
out = os.path.join(ROOT, 'Review', 'inspect', f'logo_plates_{a}.png'); sh.save(out); print(out)
