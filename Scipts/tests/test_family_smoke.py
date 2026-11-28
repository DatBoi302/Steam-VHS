"""Every family renders a dark and a light cover without an error (marked slow: ~70 renders)."""
import numpy as np, pytest
pytestmark = pytest.mark.slow

def _fams():
    import vhs_engine as v; return sorted(v.BUILDERS)

@pytest.mark.parametrize('fam', _fams())
@pytest.mark.parametrize('which', [0, 1], ids=['dark', 'light'])
def test_family_renders(render_cover, dark_light, fam, which):
    im, st = render_cover(dark_light[which], 0, family=fam)
    a = np.asarray(im)
    assert a.shape[0] >= 900 and np.isfinite(a.astype(float)).all() and a.std() > 3
