import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw
import review_sheet as rs
key = sys.argv[1] if len(sys.argv) > 1 else 'DaveTheDiver'; out = sys.argv[2] if len(sys.argv) > 2 else 'Docs/Reviews/v3-round8/seeds8.jpg'
ims = []
for s in range(8):
    im, fam = rs.render_item({'src': 'new', 'key': key, 'style': {}, 'seed': s, 'cap': ''}); print(s, fam, flush=True); ims.append((im.resize((300, 450), Image.LANCZOS), fam, s))
S = Image.new('RGB', (4 * 306 + 6, 2 * 474 + 6), (24, 24, 26)); d = ImageDraw.Draw(S)
for i, (im, fam, s) in enumerate(ims):
    x = 6 + (i % 4) * 306; y = 6 + (i // 4) * 474; S.paste(im, (x, y)); d.text((x, y + 454), 'seed %d  printed: %s' % (s, fam), fill=(255, 214, 120))
S.save(out, quality=90)
