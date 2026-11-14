import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from dataclasses import replace
from multiprocessing import get_context
from PIL import Image, ImageDraw
FAMS = ['collector', 'rental', 'tsrposter', 'arcs', 'frostlabel', 'overprint', 'memphis', 'bars']; GAMES = [1245620, 504230, 1687950, 632470, 105600, 413150]
def work(a):
    fam, g = a
    import vhs_engine as v, bench
    cap, meta = bench.load(g); st = replace(v.art_direct(cap, meta, g), family=fam, pin=True, profile='mint', wear=.3, tear=False, cutout='none', labels=(), busy=0.)
    im = v.render(cap, meta, g, st, bench.assets_for(g)).convert('RGB'); return fam, g, im, [f['type'] for f in v.LINT], v.LAYOUT.get('family')
if __name__ == '__main__':
    cw, ch = 140, 210; jobs = [(f, g) for g in GAMES for f in FAMS]
    with get_context('spawn').Pool(5) as P: res = P.map(work, jobs)
    sheet = Image.new('RGB', (len(FAMS) * (cw + 3), len(GAMES) * (ch + 13)), (24, 24, 26)); d = ImageDraw.Draw(sheet)
    for i, (fam, g, im, lint, fin) in enumerate(res):
        c, r = i % len(FAMS), i // len(FAMS); x, y = c * (cw + 3), r * (ch + 13); sheet.paste(im.resize((cw, ch), Image.LANCZOS), (x, y + 12))
        d.text((x + 1, y), f'{g} {fam}' + (' !' + ''.join(sorted({t[0].upper() for t in lint})) if lint else ''), fill=(230, 230, 230))
    sheet.save(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'Build', 'audit', 'crops.jpg'), quality=88); print(sheet.size)
