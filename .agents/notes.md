# Notes

- Reading `vhs_engine.py` (540 KB, very long lines) whole floods the context: grep for the function, then read a narrow line range.
- Edit the engine with exact-string replacements that assert one match. Line endings: `vhs_engine.py` is LF; `vhs_models.py` and `art_styles.py` are CRLF: keep each file's own.
- Run `rebaseline.py --check` alone (it uses 6 workers). After a deliberate look change: `rebaseline.py`, then `--check`.
- A builder must make its random draws before applying pinned options (`d_ = r.choice(...)`, then `st.x or d_`); `st.x or r.choice(...)` skips the draw and shifts every later choice of the seed.
- The hero reaches builders only when `style.art_source == 'hero'`. Do not add `hero is not None` conditions for anything but the picture itself; use `title_free(art)` to decide whether the real logo can be printed.
- When the engine cannot do what was asked, call `note(what, asked, did, why)`; never fall back silently.
- `review_sheet.py` and the audit scripts pass the hero in `assets`; it is ignored unless the style asks for it.
- BiRefNet-lite (best cut-out mask) takes 10 s per capsule on CPU: do not re-test it. GrabCut refinement leaks: do not re-test it.
- `np.bool_ + np.bool_` is a logical OR, not a count: wrap in `int()` when counting.
- A new family is registered in: `BUILDERS`, `FAMILY_WEIGHTS`, `OWN_TITLE_FAMS`, the spine-match exclusion tuple, `FADE_CAP`, `_LOGO_T`, the CLI `choices`, `presets.GROUPS` + `FAMILY_LABELS`.
- Building the plugin (`bun run build`) writes straight into Steam's plugin folder and restarts the live plugin.
- The title paint-out is cached on disk. A change to fill code that does not bump the key in `vhs_models._with_cache` shows NO change (stale hit). Symptom: the render is identical after an edit.
- When a render does not change after an edit, print inside the function first (is it reached? what are its inputs?) before changing the algorithm. Pass 4: the subtitle mask was being replaced upstream in `_merge_logo_gm`, so three downstream fixes did nothing.
- Review a fix on at least three seeds AND two unrelated games; a global change (e.g. `_grow_ink_boxes`) moved 18 corpus boxes and was wrong on most: prefer a narrow, gated rule.
- Corpus keys in `Docs/Corpus/new8/` are file stems (`HollowKnight`, `ObraDinn`), not display names.
- Scratch files go in the session scratchpad, not the repo; review sheets go in `Docs/Reviews/v3-round12/pN/`.
