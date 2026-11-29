"""v3 control model (Docs/v3-ToDo.md section 11): what a player sees. One control = one difference a person can see.
The engine's ~40 fields stay internal; this table maps each player control to them, and says which controls / values do anything on a given cover type
(taken from STYLE_SCHEMA's measured `families`, never guessed).
  catalogue(schema, families) -> JSON for the UI: controls (id, group, label, hint, kind, values, replaces) + by_family {family: {control: [value ids] | True}}
  resolve(controls)           -> dict(style, pool, meta_use, cutout_model, unknown)
  merge_job(job)              -> the job with job['controls'] folded into pool / style / meta_use / cutout_model (explicit job.style / job.pool entries win)
A target is an engine Style field, or 'pool.x' (the art director's pool), or 'job.x' (job level)."""
import presets as PR

def _ch(id, group, label, hint, values, **kw): return dict(id=id, group=group, label=label, hint=hint, kind='choice', values=values, **kw)
def _f(id, group, label, hint, field, kind='field'): return dict(id=id, group=group, label=label, hint=hint, kind=kind, field=field)

CONTROLS = [
    dict(id='cover_type', group='Cover', label='Cover type', hint='One cover type, a group of them, or any.', kind='family'),
    _ch('variety', 'Cover', 'How cover types are picked', "Director's choice weighs the cover types by the artwork. Even odds gives every printable cover type the same chance.",
        dict(director=("Director's choice", {'pool.curve': 'director'}), flat=('Even odds', {'pool.curve': 'flat'}))),
    dict(id='condition', group='Condition', label='Condition', hint='How worn the sleeve is.', kind='preset', preset='wear'),
    dict(id='wear_amount', group='Condition', label='Wear amount', hint='Fine control inside the condition.', kind='range', range=[0.3, 2.5], field='wear'),
    dict(id='crowding', group='Stickers', label='Crowding', hint='How much is stuck and printed on the sleeve.', kind='preset', preset='busy'),
    dict(id='sticker_count', group='Stickers', label='Sticker count', hint='The most stickers a cover may carry.', kind='range', range=[0, 5], field='pool.labels_max'),
    dict(id='invented_marks', group='Stickers', label='Made-up marks', hint="Add-on flavour that the game's data does not support: price tags, edition seals and banners, 'rental only' stamps, the peeling RENTAL / DUE BACK sticker, 'genuine' holograms. Off = only true marks.", kind='bool', field='pool.claims'),
    dict(id='stickers', group='Stickers', label='Stickers', hint='Which stickers may be used.', kind='multi', field='pool.labels'),
    _ch('title', 'Title', 'Title', "Print the game's own logo, or set the name in type.", dict(logo=('Game logo', {'logo_title': True}), text=('Plain text', {'logo_title': False}))),
    _ch('logo_colour', 'Title', 'Logo colour', 'How the logo is coloured.', dict(original=('Original', {'logo_mode': 'orig'}), one=('One colour', {'logo_mode': 'mono'}), accent=('Accent', {'logo_mode': 'accent'}), two=('Two colours', {'logo_mode': 'duo'}))),
    _ch('print_around_logo', 'Title', 'Print around the logo', 'Tagline, studio line or a plate set with the logo.', {k: (k.capitalize(), {'lockup': k}) for k in ('plain', 'tagline', 'studio', 'plate')}),
    _ch('artwork_source', 'Artwork', 'Artwork source', 'The capsule (default) or the wide hero picture.', dict(capsule=('Capsule', {'art_source': 'capsule'}), hero=('Hero picture', {'art_source': 'hero'}))),
    _ch('artwork_look', 'Artwork', 'Artwork look', 'How the picture is printed.', dict(plain=('Plain', {'art_fx': 'none'}), gradmap=('Colour map', {'art_fx': 'gradmap'}), posterize=('Poster', {'art_fx': 'posterize'}), riso=('Riso print', {'art_fx': 'riso'}),
        pop=('Pop art', {'art_fx': 'pop'}), stencil=('Stencil', {'art_fx': 'stencil'}), engrave=('Engraving', {'art_fx': 'engrave'}), comic=('Comic', {'art_fx': 'comic'}))),
    _ch('colour_grade', 'Artwork', 'Colour grade', 'The tone of the photograph.', {k: (k.capitalize(), {'grade': k}) for k in ('natural', 'film', 'dusk', 'matte', 'vivid')}),
    _ch('cutout_quality', 'Artwork', 'Character cut-out', 'Best gives the cleanest cut-out and takes about 10 seconds longer per cover (optional download).', dict(standard=('Standard', {'job.cutout_model': 'standard'}), best=('Best (slow)', {'job.cutout_model': 'best'})), only=('cutposter', 'atari', 'layered', 'noirpanel')),
    _ch('picture_size', 'Layout', 'Picture size', 'Inset in a frame, or filling the sleeve.', dict(inset=('Inset', {'layout': 'frame', 'band': 'tape', 'wrap_mode': 'overlay'}), full=('Full-bleed', {'layout': 'full', 'band': 'bleed', 'wrap_mode': 'extend'}),
        round=('Round window', {'round_window': True}))),
    _f('picture_strip', 'Layout', 'Title strip', 'The strip the title sits on.', 'strip'),
    _f('design', 'Layout', 'Design', 'The variant of this cover type.', 'motif'),
    _f('grind_strength', 'Artwork', 'Screen strength', 'How heavy the photocopy screen on a Grindhouse cover is.', 'grind_fx'),
    _f('pixel_size', 'Layout', 'Pixel size', 'How coarse the pixels are.', 'pixel_size'),
    _f('pixel_palette', 'Layout', 'Pixel colours', "The picture's own colours or a classic machine palette.", 'pixel_palette'),
    _ch('border', 'Layout', 'Border', 'The colour of the sleeve edge.', dict(black=('Black', {'frame': 'black'}), cream=('Cream', {'frame': 'cream'}))),
    _f('picture_frame', 'Layout', 'Picture frame', 'The frame around the picture.', 'frame_style'),
    _ch('tape_notch', 'Layout', 'Tape notch', 'A cut-out that shows the tape.', dict(none=('Off', {'cutout': 'none'}), face=('On the front', {'cutout': 'face'}), spine=('On the spine', {'cutout': 'spine'}))),
    dict(id='flip', group='Layout', label='Flip layout', hint='Mirror the layout.', kind='bool', field='mirror'),
    _ch('spine', 'Spine', 'Spine', 'How the spine is printed.', dict(follow=('Follow the front', {'spine_match': 'match'}), contrast=('Contrast with the front', {'spine_match': 'contrast'}), dark=('Dark', {'spine_style': 'black'}),
        artwork=('Artwork colour', {'spine_style': 'art'}), frosted=('Frosted', {'spine_style': 'glass'}), classic=('Classic', {'spine': 'classic'}), mono=('One colour', {'spine': 'mono'}), tint=('Tinted', {'spine': 'tint'}),
        bone=('Bone', {'spine': 'bone'}), stripe=('Striped', {'spine': 'stripe'}))),
    _f('spine_hue', 'Spine', 'Spine hue', 'The shade of an artwork-coloured spine.', 'spine_hue'),
    dict(id='spine_picture', group='Spine', label='Spine picture', hint='A small picture on the spine.', kind='bool', field='spine_thumb'),
    _ch('spine_emblem', 'Spine', 'Spine emblem', 'What the emblem on the spine is made from.', dict(auto=('Automatic', {'emblem_src': 'auto'}), icon=('Game icon', {'emblem_src': 'icon'}), character=('Character', {'emblem_src': 'subject'}), letter=('Letter', {'emblem_src': 'monogram'}))),
    _f('background', 'Colours', 'Background', 'The ground colour.', 'ground'),
    _f('stripes', 'Colours', 'Stripes', 'The stripe set.', 'stripes'),
    dict(id='accent', group='Colours', label='Accent', hint='The accent colour.', kind='color', field='accent'),
    dict(id='data', group='Data', label='Data to print', hint='Which store data may be printed.', kind='multi', field='job.meta_use'),
]
BY_ID = {c['id']: c for c in CONTROLS}

def _targets(c, val):
    """player value -> {target: engine value}"""
    k = c['kind']
    if k == 'choice': return dict(c['values'][val][1]) if val in c['values'] else None
    if k == 'preset': return {'pool.' + a: b for a, b in PR.pool_for(**{c['preset']: val}).items()}
    if k == 'family': return {} if val in (None, 'all', 'any', 'auto') else {'pool.' + a: b for a, b in PR.pool_for(style=val).items()}
    if k == 'range' and c['field'] == 'pool.labels_max': return {'pool.labels_max': int(val)}
    return {c['field']: val}

def resolve(controls):
    out = dict(style={}, pool={}, meta_use=None, cutout_model=None, unknown=[])
    for cid, val in (controls or {}).items():
        c = BY_ID.get(cid)
        if c is None or val in (None, 'auto'):
            if c is None: out['unknown'].append(cid)
            continue
        try: t = _targets(c, val)
        except Exception: t = None
        if t is None: out['unknown'].append('%s=%s' % (cid, val)); continue
        for tg, v_ in t.items():
            if tg.startswith('pool.'): out['pool'][tg[5:]] = v_
            elif tg.startswith('job.'): out[tg[4:]] = v_
            else: out['style'][tg] = v_
    fams = out['pool'].get('families')
    if fams and len(fams) == 1: out['style']['family'] = fams[0]                    # one named cover type is the user's choice: printed as itself
    return out

def merge_job(job):
    if not isinstance(job, dict) or not job.get('controls'): return job
    r = resolve(job['controls']); j = dict(job); j['pool'] = {**r['pool'], **(job.get('pool') or {})}; j['style'] = {**r['style'], **(job.get('style') or {})}
    if j.get('meta_use') is None and r['meta_use'] is not None: j['meta_use'] = r['meta_use']
    if not j.get('cutout_model') and r['cutout_model']: j['cutout_model'] = r['cutout_model']
    j['controls_unknown'] = r['unknown']; return j

def _fam_ok(schema_by, field, fam):
    e = schema_by.get(field)
    if e is None: return True
    f = e.get('families', '*'); return f == '*' or fam in str(f).split()

def catalogue(schema, families):
    sb = {e['field']: e for e in schema}; cs = []; by = {f: {} for f in families}
    for c in CONTROLS:
        d = {k: c[k] for k in ('id', 'group', 'label', 'hint', 'kind', 'only') if k in c}; repl = set()
        if c['kind'] == 'choice':
            d['values'] = [dict(id=v, label=l) for v, (l, _) in c['values'].items()]
            for _, t in c['values'].values(): repl |= {k for k in t if '.' not in k}
            for f in (c.get('only') or families):
                ok = [v for v, (_, t) in c['values'].items() if any('.' in k or _fam_ok(sb, k, f) for k in t)]
                if ok: by[f][c['id']] = ok
        elif c['kind'] == 'preset':
            d['values'] = [dict(id=x['id'], label=x['label'], hint=x.get('desc', '')) for x in (PR.WEAR if c['preset'] == 'wear' else PR.BUSY)]; repl = {'profile', 'wear'} if c['preset'] == 'wear' else {'busy', 'labels_max'}
            for f in families: by[f][c['id']] = True
        elif c['kind'] == 'family':
            repl = {'family'}
            for f in families: by[f][c['id']] = True
        else:
            fld = c['field']; e = sb.get(fld.split('.')[-1] if fld.startswith('pool.') else fld)
            if e is not None and e.get('values') is not None: d['values_from'] = e['values']; d['value_labels'] = e.get('value_labels') or e.get('labels')
            if 'range' in c: d['range'] = c['range']
            if '.' not in fld: repl = {fld}
            for f in families:
                if '.' in fld or _fam_ok(sb, fld, f): by[f][c['id']] = True
        d['replaces'] = sorted(repl); cs.append(d)
    return dict(controls=cs, by_family=by)
