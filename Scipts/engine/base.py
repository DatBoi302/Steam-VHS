"""Imports, the guarded ImageDraw (every sleeve print goes through constraints), paths, fonts table, panel geometry, colours, top-level switches.
Moved verbatim out of vhs_engine.py (codebase pass step 4); the old names stay importable from vhs_engine."""
import family_specs as FS
import wear_decals as WD
import random, argparse, math, os, re, sys, urllib.request, urllib.parse, zlib
from dataclasses import dataclass, field, replace
from functools import lru_cache
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import extend_lab as XL
import logo_engine as LG
import vhs_scan as VS
import constraints as CN                         # shared constraint layer: geometry (GEO), the tagged print registry (PRINT) and the gates every print goes through
ImageDraw = CN.guard_imagedraw(ImageDraw)         # ImageDraw.Draw(<sleeve canvas>).text() -> CN.gate: studio / rating / badge once per cover, GEO.safe off the trim, registered

W, H = CN.GEO.W, CN.GEO.H
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FROZEN = bool(getattr(sys, 'frozen', False))
RES_DIR = os.environ.get('VHS_RES_DIR') or (os.path.join(os.path.dirname(sys.executable), 'resources') if FROZEN else os.path.normpath(os.path.join(HERE, '..', 'Resources')))      # studios/, presets.json, taglines.json
ASSET_DIR = os.environ.get('VHS_ASSET_DIR') or (os.path.join(os.path.dirname(sys.executable), 'assets') if FROZEN else os.path.normpath(os.path.join(HERE, '..', 'Assets')))      # steam_mark.png + glyphs/ (the pooled logos); a frozen exe MUST ship them beside itself
FONT_DIR = os.environ.get('VHS_FONT_DIR') or (os.path.join(os.path.dirname(sys.executable), 'fonts') if FROZEN else os.path.normpath(os.path.join(HERE, '..', 'Resources', 'fonts')))
FONTS = {'bebas': ('BebasNeue-Regular.ttf', 'bebasneue'), 'semi': ('BarlowCondensed-SemiBold.ttf', 'barlowcondensed'),
         'med': ('BarlowCondensed-Medium.ttf', 'barlowcondensed'),
         'black': ('ArchivoBlack-Regular.ttf', 'archivoblack'), 'mich': ('Michroma-Regular.ttf', 'michroma'), 'lilita': ('LilitaOne-Regular.ttf', 'lilitaone'),
         'creep': ('Creepster-Regular.ttf', 'creepster'), 'serif': ('Cinzel[wght].ttf', 'cinzel', 700), 'marc': ('Marcellus-Regular.ttf', 'marcellus'), 'pirata': ('PirataOne-Regular.ttf', 'pirataone'), 'metal': ('MetalMania-Regular.ttf', 'metalmania'),
         'mont9': ('Montserrat[wght].ttf', 'montserrat', 900), 'mont8': ('Montserrat[wght].ttf', 'montserrat', 800), 'mont7': ('Montserrat[wght].ttf', 'montserrat', 700), 'mont5': ('Montserrat[wght].ttf', 'montserrat', 500), 'mont4': ('Montserrat[wght].ttf', 'montserrat', 400),
         'orb': ('Orbitron[wght].ttf', 'orbitron', 800), 'osw': ('Oswald[wght].ttf', 'oswald', 600), 'rajd': ('Rajdhani-SemiBold.ttf', 'rajdhani'), 'lato9': ('Lato-Black.ttf', 'lato'), 'hand': ('Caveat[wght].ttf', 'caveat', 700), 'lato4': ('Lato-Regular.ttf', 'lato'), 'type': ('SpecialElite-Regular.ttf', 'apache:specialelite')}
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
CREAM = (236, 228, 206); BLACK = (18, 18, 20); GREY = (150, 146, 136)
# front panel geometry
AX0, AX1, AY0 = CN.GEO.art_x0, CN.GEO.art_x1, CN.GEO.art_y0          # art slot x-range / top (6px margin)

# ---- focus: what a crop / sticker must not cut or cover = YuNet faces (always, in-engine) + baked-title boxes (job field assets['scan']['title'], normalised 0..1 of the capsule). rebuilt per render
from engine.state import ASSETS, NOTES, FOCUS, LINT, ART_FX, LAYOUT   # the six per-render containers (one place, each documented there: who resets, who writes); mutate in place, never rebind
FRONT0, MARGIN = CN.GEO.face_x0, CN.GEO.safe_pref               # front panel starts right of the spine seam; every printed element keeps >= MARGIN px (~4%) from the panel edges
RENTAL_STICKER = os.environ.get('VHS_RENTAL_STICKER', '1') != '0'      # the 'rental' label's peeling sticker was dead code until session 3 (never drawn); the user likes it: ON (users switch it off via the Stickers / marks setting)
SLOP = {'mint': 0., 'sunned': .12, 'basement': .30, 'rental': .45}     # chance that a cover was stickered by someone who did not care: stickers go to their usual corner even over a face / title
TITLE_DETECT = os.environ.get('VHS_TITLE_DETECT', '1') != '0'   # find baked titles in-engine when the job gives no scan.title
SUBJECT_ON = os.environ.get('VHS_SUBJECT', '1') != '0'   # U-2-Netp subject mass steers every crop / cut-out (0 = off)
FOCUS_ON = os.environ.get('VHS_FOCUS', '1') != '0'      # 0 = lint only, no avoidance (A/B tests)
FACE_W, TITLE_W = 1.5, 1.0
