"""Model registry (codebase pass step 2b, 2026-11-22): every model the engine can use, grouped by ROLE, with the ranking, the switch and the fallback of each role in ONE place.

Project rules this file serves (AGENTS.md "Models: modular, optional, flexible"):
  - every model is optional; a role always has a fallback (named below) and a missing / failing model is logged, never a crash;
  - a role may have SEVERAL candidate models; the best installed one is used unless the job / env names another (switches below);
  - presence is reported to the plugin (`--options --for-job` -> facts.models) FROM THIS TABLE, so the report cannot drift from the code.
Adding a model = add a `ModelSpec` row here (+ the file in Models/, + a row in Docs/guides/MODELS-HANDOFF.md and Docs/research/MODEL-USAGE.md) and give its role a runner in vhs_models.py.
Adding a role = add a `ModelRole` row and its fallback. This module imports nothing heavy (no onnxruntime, no numpy): it is data + a resolver, testable without the models.

`vhs_models` still owns loading, caching and running a model (the runners); this file only decides WHICH one."""
from dataclasses import dataclass


@dataclass(frozen=True)
class ModelSpec:
    key: str                  # short name used in job fields / env / logs ('lama', 'migan', 'u2netp', ...)
    file: str                 # file name looked up by vhs_models._find (never a path)
    role: str                 # the ModelRole name
    rank: int                 # higher = better; `auto` picks the best INSTALLED rank
    size_mb: float
    licence: str
    source: str
    note: str = ''
    runtime: str = 'onnxruntime'     # 'opencv' = runs on cv2.dnn, needs no onnxruntime


@dataclass(frozen=True)
class ModelRole:
    name: str
    doc: str
    fallback: str             # what the engine does with NO model of this role (logged in used.fallbacks when it matters)
    job_field: str = ''       # job field that picks a candidate ('' = no switch yet)
    env: str = ''             # env switch with the same meaning
    default_when_none: str = ''   # the candidate key the engine has always used when nothing is chosen (documentation; `auto` ranks)


MODELS = (
    ModelSpec('lama', 'lama_fp32.onnx', 'fill', 2, 208, 'Apache-2.0', 'Carve/LaMa-ONNX', 'big-hole title fill; fixed 512x512 crop around the hole'),
    ModelSpec('migan', 'migan_pipeline_v2.onnx', 'fill', 1, 28, 'MIT (Places2 / FFHQ training data research-licensed)', 'MI-GAN pipeline v2', 'small-hole fill; also the strip extender'),
    ModelSpec('birefnet', 'birefnet_lite_fp16.onnx', 'cutout', 2, 115, 'MIT', 'BiRefNet lite fp16', 'best-quality cut-out, ~10 s a capsule on CPU (cutout_hq)'),
    ModelSpec('u2netp', 'u2netp.onnx', 'cutout', 1, 4.6, 'Apache-2.0', 'U-2-Netp', 'default saliency cut-out; also the hint for the depth cut-out'),
    ModelSpec('depth_anything', 'depth_anything_v2_small_q.onnx', 'depth', 1, 27, 'Apache-2.0', 'Depth Anything V2 Small int8', 'relative depth; feeds depth fx and the depth cut-out'),
    ModelSpec('yunet', 'face_detection_yunet_2023mar.onnx', 'faces', 1, .2, 'MIT', 'OpenCV Zoo YuNet', 'face boxes (keeps faces clear of stickers / titles)', 'opencv'),
    ModelSpec('ppocr_det', 'text_det_ppocrv4.onnx', 'text', 1, 4.7, 'Apache-2.0', 'PaddleOCR PP-OCRv4 detector (RapidOCR)', 'where text is on the capsule (title erase boxes)', 'opencv'),
)

ROLES = {r.name: r for r in (
    ModelRole('fill', 'paint a hole (the baked-in title) with the picture\'s own surroundings', 'no neural fill: the title is cropped away or the dither / flat fill is used (reason `no_model`)', 'fill_model', 'VHS_FILLMODEL', 'auto'),
    ModelRole('cutout', 'cut the main figure out of the picture (figure covers, spine figure)', 'the depth cut-out (depth_fx.fg_alpha), else no cut-out', 'cutout_model', 'VHS_CUTOUT (best | standard), VHS_SUBJECT', 'u2netp'),
    ModelRole('depth', 'relative depth of the picture', 'no depth effects; the saliency cut-out is used alone', '', 'VHS_DEPTHMODEL (0 = off)', 'depth_anything'),
    ModelRole('faces', 'face boxes', 'no face avoidance (the cv2 cascade is not used)', '', '', 'yunet'),
    ModelRole('text', 'text boxes on the capsule', 'the engine\'s own edge-based title finder (logo_title_box / title_boxes_art)', '', 'VHS_TITLE_DETECT', 'ppocr_det'),
)}


def candidates(role):
    """the role's models, best first"""
    return sorted((m for m in MODELS if m.role == role), key=lambda m: -m.rank)

def spec(key_or_file):
    for m in MODELS:
        if key_or_file in (m.key, m.file): return m
    return None

def file(key):
    m = spec(key)
    if m is None: raise KeyError(key)
    return m.file

def resolve(role, installed, want=None, purpose='final'):
    """Which model of `role` to use. installed(file) -> bool. want = a candidate key, 'auto' or None (= auto).
    Returns (ModelSpec or None, note) where note is '' or a sentence for used.fallbacks (asked X, got Y / none, and why).
    auto = the highest-ranked INSTALLED candidate. A named candidate that is not installed falls back to auto (never an error). An unknown name is treated as auto and noted.
    `purpose` ('final' | 'preview') is accepted now so a faster model can serve live previews later without a redesign; it changes nothing yet."""
    cand = candidates(role); keys = {m.key for m in cand}; note = ''
    want = (str(want).lower() if want else 'auto')
    if want != 'auto' and want not in keys: note = f'{role}: unknown model "{want}", using auto'; want = 'auto'
    if want != 'auto':
        m = next(m for m in cand if m.key == want)
        if installed(m.file): return m, ''
        note = f'{role}: asked {want}, not installed'
    for m in cand:
        if installed(m.file): return m, note
    return None, (note or f'{role}: no model installed') + f'; fallback: {ROLES[role].fallback}'

def facts(installed, in_use=None):
    """presence report for the plugin: {role: {candidates: [{key, file, installed, rank, size_mb}], in_use}}; in_use = {role: key} the caller already resolved"""
    out = {}
    for name in ROLES:
        out[name] = dict(candidates=[dict(key=m.key, file=m.file, installed=bool(installed(m.file)), rank=m.rank, size_mb=m.size_mb) for m in candidates(name)], in_use=(in_use or {}).get(name), fallback=ROLES[name].fallback)
    return out
