# Notes

- Reading `vhs_engine.py` (430 KB, very long lines) whole floods the context: grep for the function, then read a narrow line range.
- Edit the engine with exact-string replacements that assert one match; the file is LF.
- Run `rebaseline.py --check` alone (it uses 6 workers). After a deliberate look change: `rebaseline.py`, then `--check`.
- A builder must make its random draws before applying pinned options (`d_ = r.choice(...)`, then `st.x or d_`); `st.x or r.choice(...)` skips the draw and shifts every later choice of the seed.
- The hero reaches builders only when `style.art_source == 'hero'`. Do not add `hero is not None` conditions for anything other than the picture itself; use `title_free(art)` to decide whether the real logo can be printed.
- When the engine cannot do what was asked, call `note(what, asked, did, why)`; never fall back silently.
- `review_sheet.py` and the audit scripts pass the hero in `assets`; it is ignored unless the style asks for it.
- `vhs_models.py` and `art_styles.py` are CRLF, `vhs_engine.py` is LF: keep each file's line endings when editing.
- BiRefNet-lite (best cut-out mask) takes 10 s per capsule on CPU: do not re-test it. GrabCut refinement leaks: do not re-test it.
- `np.bool_ + np.bool_` is a logical OR, not a count: wrap in `int()` when counting edge touches.
- A new family is registered in: `BUILDERS`, `FAMILY_WEIGHTS`, `OWN_TITLE_FAMS`, the spine-match exclusion tuple, `FADE_CAP`, `_LOGO_T`, the CLI `choices`, `presets.GROUPS` + `FAMILY_LABELS`.
- Building the plugin (`bun run build`) writes straight into Steam's plugin folder and restarts the live plugin.
