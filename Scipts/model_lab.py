"""Model lab (dev tool): capture the (picture, hole) pairs the engine hands the title paint-out, then compare fill strategies on them.

  python Scipts/model_lab.py capture seed Game[:family] ...   -> Docs/Reviews/model-lab/cap/<Game>_<family>.npz   (VHS_MODELS_CACHE is forced off)
  python Scipts/model_lab.py fill  Game[:family] ...          -> Docs/Reviews/model-lab/fill_<Game>_<family>.png  (a row of strategies, hole region only)
Strategies live in STRATS (name -> f(rgb, hole) -> rgb). Look at the PNGs: the owner's rule is eyes, never the numbers alone."""
import os, sys, time
os.environ['VHS_MODELS_CACHE'] = '0'
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np, cv2
OUT = os.path.normpath(os.path.join(HERE, '..', 'Docs', 'Reviews', 'model-lab')); CAP = os.path.join(OUT, 'cap'); os.makedirs(CAP, exist_ok=True)

def capture(seed, specs):
    import vhs_models as vm, review_sheet as rs
    orig = vm._fill; box = {}
    def spy(rgb, hole, feather, gate, max_hole, info):
        box.setdefault('calls', []).append((rgb.copy(), hole.copy(), feather)); return orig(rgb, hole, feather, gate, max_hole, info)
    vm._fill = spy
    for a in specs:
        k, *rest = a.split(':'); fam = rest[0] if rest else 'auto'; box.clear()
        it = {'src': 'new', 'key': k, 'seed': seed, 'cap': ''}
        if rest: it['style'] = {'family': fam}
        rs.render_item(it)
        for i, (rgb, hole, fe) in enumerate(box.get('calls', [])):
            ys, xs = np.where(hole > 0); print(k, fam, 'call', i, 'hole bbox', (xs.min(), ys.min(), xs.max(), ys.max()), 'share %.3f' % hole.mean())
            np.savez_compressed(os.path.join(CAP, '%s_%s_%d.npz' % (k, fam, i)), rgb=rgb, hole=hole, feather=fe)
        if not box.get('calls'): print(k, fam, 'no paint-out call')

if __name__ == '__main__':
    if sys.argv[1] == 'capture': capture(int(sys.argv[2]), sys.argv[3:])
