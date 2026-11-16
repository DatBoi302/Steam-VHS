import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, cv2
from PIL import Image
import review_sheet as rs, new8, vhs_engine as v
k = sys.argv[1]; seed = int(sys.argv[2]); out = sys.argv[3]
im, fam = rs.render_item({'src': 'new', 'key': k, 'seed': seed, 'cap': '', 'style': {'family': sys.argv[4]} if len(sys.argv) > 4 else {}})
print(fam, v.LAYOUT_DBG.get('logo_match'))
lm = v._LOGO_GM.get('m'); art = v._LOGO_GM.get('art')
if lm is None: print('no logo mask'); sys.exit()
a = np.asarray(art.convert('RGB')).copy(); a[lm > .5] = (0.4 * a[lm > .5] + 0.6 * np.array([255, 0, 255])).astype(np.uint8)
cv2.imwrite(out, cv2.cvtColor(a, cv2.COLOR_RGB2BGR)); print(art.size, out)
