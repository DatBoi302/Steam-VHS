# Adding a family (checklist, v2)

1. **Reference first**: look at 3-5 real examples; describe in 5 lines (ground, picture shape, title treatment, fixed micro-copy, spine stack). If the owner supplies art (a game cover in the style), trace its anatomy, do not copy it.
2. **Prototype in isolation** (a throwaway script on 3-4 sources: a character, a flat poster, a dark photoreal, a painterly one) and show the owner **before** integrating. Proof of concept -> sign-off -> integration.
3. **Write `build_<family>(art, meta, st, pal, plan, n, seed)`** with the shared widgets: picture first, then title (own typeset or the real logo), credit, spine, then register everything (`stamp`, `reg`), set `LAYOUT['box']`, `LAYOUT['vhs_rect']`, `LAYOUT['ground']`, `LAYOUT['own_title']`.
4. **Register** in `BUILDERS`, `FAMILY_WEIGHTS` (start at .05), `OWN_TITLE_FAMS` (if it typesets its own title), the `spine_match` exclusion tuple or `MATCH_ALWAYS`, the CLI `--family` choices, and the preset catalogue (`GROUPS`, `FAMILY_LABELS`).
5. **Handle protected content**: windows through the shared crop / fit helpers so face / title boxes map onto the print; a corner picker (`corner_pick`) for bursts; legibility plates.
6. **Subject-dependent styles** (cut-out, ink print) get a subject gate and a fallback (flat-art mode, else another family); never ship a style that fails silently on a source it cannot handle.
7. **Verify**: 6+ sources incl. dark / pale / text-heavy / no logo / no hero; the full-family sheet; `VHS_LINT_FAMILY=<fam>` lint with labels (0 findings, or each one explained); parity baselines re-saved; look at wear examples (pristine, average, poor) so the family reads under damage.
8. **Fold it into the previews**: the family card renders automatically; check it beside its neighbours - a family that looks weaker than the rest is not finished (Arcs and Sleeve were rebuilt for exactly that).
