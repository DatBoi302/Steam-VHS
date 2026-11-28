"""Family registry: BUILDERS (name -> builder) and build_ink(), the dispatcher every render uses.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import random
import numpy as np
from engine.state import LAYOUT
from engine.base import H, SLOP
from engine.family_tables import OWN_TITLE_FAMS
from engine.cutout import cutout_geom
from engine.focus import PRINT, reg, obstacle_pen, subject_cov
from engine.spine import spine_marks
from engine.parts import vhs_pass
from engine.families.arcs import build_arcs
from engine.families.atari import build_atari
from engine.families.bars import build_bars
from engine.families.brandblock import build_brandblock
from engine.families.budget import build_budget
from engine.families.collector import build_collector
from engine.labels import apply_labels, place_extras, log_missed
from engine.families.colorspine import build_colorspine
from engine.families.cutposter import build_cutposter
from engine.families.dotmatrix import build_dotmatrix
from engine.families.euro import build_euro
from engine.families.frostlabel import build_frostlabel
from engine.families.gigposter import build_gigposter
from engine.families.grid80 import build_grid80
from engine.families.grindhouse import build_grindhouse
from engine.families.horror import build_horror
from engine.families.kids import build_kids
from engine.families.layered import build_layered
from engine.families.memphis import build_memphis
from engine.families.noir import build_noir
from engine.families.noirpanel import build_noirpanel
from engine.families.obi import build_obi
from engine.families.overprint import build_overprint
from engine.families.paperback import build_paperback
from engine.families.paperprint import build_paperprint
from engine.families.pixelart import build_pixelart
from engine.families.poster import build_poster
from engine.families.rental import build_rental
from engine.families.retro import build_retro
from engine.families.ribbon import build_ribbon
from engine.families.sleeve import build_sleeve
from engine.families.sunset import build_sunset
from engine.families.tsrposter import build_tsrposter
from engine.families.typecard import build_typecard
from engine.families.wrap import build_wrap

BUILDERS = {'grindhouse': build_grindhouse, 'poster': build_poster, 'budget': build_budget, 'retro': build_retro, 'euro': build_euro, 'kids': build_kids, 'horror': build_horror, 'obi': build_obi, 'wrap': build_wrap, 'ribbon': build_ribbon, 'bars': build_bars, 'grid80': build_grid80, 'sunset': build_sunset, 'layered': build_layered, 'cutposter': build_cutposter, 'atari': build_atari, 'frostlabel': build_frostlabel, 'noirpanel': build_noirpanel, 'dotmatrix': build_dotmatrix, 'pixelart': build_pixelart, 'collector': build_collector, 'rental': build_rental, 'colorspine': build_colorspine, 'noir': build_noir, 'sleeve': build_sleeve, 'paperprint': build_paperprint, 'overprint': build_overprint, 'tsrposter': build_tsrposter, 'memphis': build_memphis, 'brandblock': build_brandblock, 'arcs': build_arcs, 'gigposter': build_gigposter, 'paperback': build_paperback, 'typecard': build_typecard}

def build_ink(art, m, st, pal, plan, n, seed):
    LAYOUT.clear(); LAYOUT['seed'] = seed; LAYOUT['family'] = st.family; LAYOUT['own_title'] = st.family in OWN_TITLE_FAMS; LAYOUT['fam'] = st.family; LAYOUT['busy_n'] = len(st.labels or ()); LAYOUT['sloppy'] = random.Random(seed * 131 + 7).random() < SLOP.get(st.profile, 0.); PRINT.reset(m, sloppy=LAYOUT['sloppy']); ink = BUILDERS[st.family](art, m, st, pal, plan, n, seed)
    if st.cutout in ('face', 'spine'):                                                                  # the notch goes where it cuts no face / baked title / earlier print, and keeps ~30px clear of them (the owner: 'spawn a bit further away from the edge title'); spine arch: fixed spot; none if every try would
        sp_ex_ = [it_.box for it_ in PRINT.items if it_.panel == 'spine' and it_.kind != 'cutout'] + ([tuple(LAYOUT['vhs_rect'])] if LAYOUT.get('vhs_rect') else []) if st.cutout == 'spine' else []                       # a spine arch keeps off the spine's own prints (hand-drawn VHS box included)
        n_try = 14; rcs = [cutout_geom(st.cutout, seed + 97 * t, rect_only=True)[1] for t in range(n_try)]                  # rank the spots by their rects (cheap); build only the winner's mask
        pens = [obstacle_pen((rc_[0] - 34, rc_[1] - 26, rc_[2] + 34, rc_[3] + 26) if st.cutout == 'face' else (rc_[0] - 3, rc_[1] - 6, rc_[2] + 3, rc_[3]), sp_ex_) + (2. * subject_cov(rc_) if st.cutout == 'face' else 0.) for rc_ in rcs]; k_ = int(np.argmin(pens)); tries = [None] * n_try; tries[k_] = cutout_geom(st.cutout, seed + 97 * k_)      # LT40: the face notch also keeps off the character (it punched into DEATHLOOP's fist). (14 spots: a big baked title - Balatro's - leaves few clear ones)
        if pens[k_] < .05 or (LAYOUT.get('sloppy') and pens[k_] < .75 and st.cutout != 'spine'): LAYOUT['cutout'] = tries[k_][0]; reg('cutout', tries[k_][1]); LAYOUT['cutout_seed'] = seed + 97 * k_          # LT27 (owner): a sloppy cover may crowd its FACE notch, but the spine notch never clips a spine print (WARNING box on L4D2)
    vhs_pass(ink, seed); bx_ = LAYOUT.get('box'); LAYOUT['inset'] = bool(bx_ is not None and (bx_[2] - bx_[0] < 440 or bx_[3] - bx_[1] < .8 * H)); LAYOUT['pic'] = tuple(bx_) if bx_ is not None else None; apply_labels(ink, m, st, pal); place_extras(ink, m, st, pal); log_missed(st); spine_marks(ink, m, seed, st); return ink
