"""Meta (game facts) and Style (every art-director choice) records, wear PROFILES.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import re
from dataclasses import dataclass, field

@dataclass
class Meta:
    title: str = 'Untitled'; dev: str = 'Studio Name'; publisher: str = ''; year: str = '2026'
    tags: tuple = ('Action', 'Adventure'); badge: str = ''; slogan: str = ''; rating: str = ''; emblem: str = ''
    subtitle: str = ''; score: str = ''; catno: str = ''; runtime: str = '120 MIN'; appid: int = 0; all_tags: tuple = ()   # score = 'NUM|LABEL' e.g. '89|CRITIC SCORE'
    def __post_init__(self):                                                                          # near-synonym tags
        if str(self.dev or '').strip().lower() in ('unknown studio', 'unknown', 'studio name', 'n/a'): self.dev = ''       # LT49 (live test): a placeholder studio is no studio: nothing prints ("A UNKNOWN STUDIO PRODUCTION") (Roguelike / Roguelite, Action Roguelike / Roguelite) would print twice on one band
        for f_ in ('tags', 'all_tags'):
            seen, out = set(), []
            for t in getattr(self, f_) or ():
                ks = {re.sub(r'[^a-z]', '', w_)[:6] for w_ in str(t).lower().split() if len(re.sub(r'[^a-z]', '', w_)) >= 7}
                if ks and ks & seen: continue
                seen |= ks; out.append(t)
            object.__setattr__(self, f_, tuple(out))

@dataclass
class Style:
    frame: str = 'black'     # black | cream
    busy: object = None      # 0..1 how crowded the print is (stickers / seals / labels beyond the base set); None = decided by the art director (higher on mint / sealed copies, which have no wear to carry the look)
    pin: bool = False        # True = the caller fixed the family on purpose (never swapped for a title-safe one)
    spine: str = 'auto'      # classic | mono | tint | bone | stripe | auto
    band: str = 'auto'       # tape (inset art) | bleed (art extended to full height, strip band over it) | auto
    wear: float = 1.3        # 0.3 light .. 2.5 wrecked (intensity; the UI range); `profile` decides WHAT kind of wear. Sealed / mint: only the film sheen + spine-fold depth (every damage key is 0)
    profile: str = 'rental'  # mint | rental | sunned | basement
    tear: object = None      # None=auto, True/False force
    corners: object = None   # worn corners: None=auto
    labels: tuple = ()       # 'rental' (peeling sticker), 'burst' (printed starburst badge)
    board: bool = False      # True = thick card stock (box sets / wide caps): tears + corner tips expose brown board. False = paper-over-plastic VHS sleeve
    wrap_mode: object = None  # wrap family: 'overlay' | 'extend' | None=auto
    serif: object = None     # wrap family: serif title (None=by hash)
    spine_tone: float = .34  # wrap family: mean brightness of the frosted spine (.24 dark .. .5 pale)
    mirror: object = None    # graphic families: mirrored layout (None = by seed)
    layout: object = None    # graphic families: 'frame' (picture in a graphic frame) | 'full' (picture dominates the sleeve) | None = by seed
    art_source: object = None # 'capsule' (default: None is the same) | 'hero' = use the wide title-free hero picture instead (v3: an explicit choice on every family that can take it, never automatic)
    logo_title: object = None # True / None = the supplied logo is the title wherever the family prints one | False = typeset title everywhere (v3: the ~80 % draw is the art director's, visible in the style)
    overprint_layout: object = None # overprint: inset (whole art beside a strip) | bleed (type on a quiet art edge)
    strip: object = None     # overprint: none | dark | tint | paper (left strip behind the vertical title)
    studio_style: object = None # studio mark: plain | bar | box (None = by studio name)
    spine_hue: object = None # collector art spine: deep (vivid, darker) | soft (pastel, dominant hue) | sky (pastel from the TOP band's colour) | None = by seed
    frame_style: object = None # collector picture frame: gold | double | rounded | ornate | none
    spine_style: object = None # collector: 'black' | 'art' (spine takes the art's own colour) | 'glass' (frosted blur of the art edge) | None = by seed
    allowed: tuple = ()      # families the caller restricted the draw to (pool.families, set by art_direct): a title-safe swap stays inside it; a one-entry pool also sets `pin`
    spine_match: object = None   # spine takes the cover's colourway: 'match' | 'contrast' (stock) | None = auto: 'match' always on MATCH_ALWAYS families, ~80% of seeds on the rest, never on wrap / overprint / colorspine / atari / frostlabel / noirpanel / dotmatrix (they have a fixed spine design)
    art_fx: object = None    # printed-art look: none | gradmap (3-colour ramp) | posterize (flat screenprint inks) | riso (2-ink halftone); None = by seed (~14% of covers on picture families)
    grade: object = None     # collector: natural | film | dusk | matte | vivid (tonal grade of the key art)
    lockup: object = None    # collector: plain | tagline | studio | plate (print around the front logo)
    emblem_src: object = None # collector: auto | icon | subject | monogram (what the round spine emblem shows)
    spine_thumb: object = None # collector: framed thumbnail on the spine (None = by seed, ~65%)
    motif: object = None     # sleeve: numeral | fan | ring (None = by seed)
    round_window: object = None # rental: rounded picture window (None = by seed)
    logo_mode: object = None # collector: 'auto' | 'orig' | 'mono' | 'accent' | 'duo' (how the real logo is recoloured)
    _spine_logo_treatment: str = field(default='after', repr=False, compare=False) # internal AD variant; deliberately not a public pool/style field
    ground: object = None    # graphic families: cream | black | charcoal | paper (None=by seed)
    stripes: object = None   # stripe set (arcs, ribbon, sleeve, sunset): rainbow | muted | sunset | cool | art (the artwork's own hue)
    grid: object = None      # ribbon family: graph-paper lines
    accent: object = None    # bars / grid80 family: print colour (rgb tuple)
    invert: object = None    # bars family: accent ground instead of black
    family: str = 'auto'     # poster | budget | retro | euro | kids | auto
    pixel_size: object = None     # pixelart family: small | medium | large (None = by seed)
    grind_fx: object = None       # grindhouse family: how heavy the photocopy screen is: faint | light | standard | heavy (None = by seed, 'standard' about two covers in three)
    pixel_palette: object = None  # pixelart family: art (the picture's own colours) | pico8 | c64 | gameboy (None = by seed)
    duo: object = None       # budget family: force one-colour duotone window (None=auto from art)
    read_down: bool = True   # spine text reads top->bottom (US VHS convention)
    cutout: str = None       # tape-grab notch: None = art director's choice | 'none' | 'face' (notch in the right edge of the front, tape visible) | 'spine' (arch at the bottom of the spine). never both
    wear_kinds: object = None     # wear: pin WHICH damage kinds this cover gets (list of fray edgewear creases scratches residue ring tide strip sharpie chips); None = the art director draws them (kind_bias by family + cover tone). A sleeved profile still carries none
    wear_bias: object = None      # wear: False = the art director's say is off, kinds drawn from the flat base weights (the 'random' pipeline); None / True = art director
    depth_fx: str = None     # depth-aware print effects (needs assets['depth']): plate | halo | shadow | dof | pop | mix, '+'-joined. prototype, see depth_fx.py

# wear profiles: multipliers on each damage channel (x Style.wear). fade = sun, stain = water, sticker = rental residue
PROFILES = {
    'mint':     dict(edge=0., crack=0., scuff=0., rub=0., grime=0., tear=0., corner=0., fade=0., stain=0., paper=.0, fold=0.),      # in its plastic: NO damage of any kind (owner rule: sleeved artworks carry none)
    'nearmint': dict(edge=0., crack=.10, scuff=.08, rub=.10, grime=.10, tear=0., corner=0., fade=0., stain=0., paper=.0, fold=.18),   # unsleeved but near-perfect: crisp die-cut edge, only the faintest touch of handling (a soft corner, a hairline crease)
    'rental':   dict(edge=1., crack=1., scuff=1., rub=1., grime=1., tear=.45, corner=.9, fade=.12, stain=0., paper=.2),
    'sunned':   dict(edge=.7, crack=.6, scuff=.6, rub=.8, grime=.6, tear=.1, corner=.5, fade=1., stain=0., paper=.9),
    'basement': dict(edge=1.1, crack=.9, scuff=.8, rub=1., grime=1.6, tear=.35, corner=1., fade=.2, stain=1., paper=.5),
    'sealed':   dict(edge=0., crack=0., scuff=0., rub=0., grime=0., tear=0., corner=0., fade=0., stain=0., paper=.0, fold=0.),      # still in the shrink-wrap: pristine under a plastic film (apply_film); NO damage of any kind
}

for _k, _v in {'mint': (0., 0., 0.), 'nearmint': (.18, .05, 0.), 'rental': (.30, .5, .26), 'sunned': (.22, .4, .16), 'basement': (.48, .6, .40), 'sealed': (0., 0., 0.)}.items(): PROFILES[_k].update(rim=_v[0], seam=_v[1], cap=_v[2], film={'sealed': 1., 'mint': .7}.get(_k, 0.), pristine=1. if _k in ('mint', 'sealed', 'nearmint') else 0.)      # LT64 (owner: leftover white wear on the spine, HEAVILY): rim and spine-cap speckle roughly halved
for _k, _d in {'sealed': 0., 'mint': 0., 'nearmint': .25, 'rental': 1., 'sunned': .8, 'basement': 1.2}.items(): PROFILES[_k]['dmg'] = _d      # dmg = how many / how strong the shared damage decals are (wear_decals.py); 0 under plastic
FORCE_DAMAGE = None      # dev: list of wear_decals kinds to force on every cover
for _v in PROFILES.values(): _v.setdefault('fold', 1.)      # fold = how much of the sleeve's big folds / stray creases and dust specks show (0 = none, 1 = full)      # mint / sealed copies are still in their plastic: no wear on the paper edges
