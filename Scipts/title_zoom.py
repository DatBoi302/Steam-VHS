import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image
import review_sheet as rs
key = sys.argv[1]; seeds = [int(x) for x in sys.argv[2].split(',')]; out = sys.argv[3]; box = tuple(int(x) for x in sys.argv[4].split(',')) if len(sys.argv) > 4 else (119, 80, 600, 360)
ims = []
for s in seeds:
    im, fam = rs.render_item({'src': 'new', 'key': key, 'style': {}, 'seed': s, 'cap': ''}); ims.append(im.crop(box)); print(s, fam, flush=True)
w, h = ims[0].size; S = Image.new('RGB', (w * len(ims) + 6 * (len(ims) - 1), h), (24, 24, 26))
for i, im in enumerate(ims): S.paste(im, (i * (w + 6), 0))
S.save(out, quality=93)
