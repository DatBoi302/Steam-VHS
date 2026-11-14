# Notes

- Reading `vhs_engine.py` (430 KB, very long lines) whole floods the context: grep for the function, then read a narrow line range.
- Edit the engine with exact-string replacements that assert one match; the file is LF.
- Run `rebaseline.py --check` alone (it uses 6 workers). After a deliberate look change: `rebaseline.py`, then `--check`.
- A builder must make its random draws before applying pinned options (`d_ = r.choice(...)`, then `st.x or d_`); `st.x or r.choice(...)` skips the draw and shifts every later choice of the seed.
- The hero reaches builders only when `style.art_source == 'hero'`. Do not add `hero is not None` conditions for anything other than the picture itself; use `title_free(art)` to decide whether the real logo can be printed.
- When the engine cannot do what was asked, call `note(what, asked, did, why)`; never fall back silently.
- `review_sheet.py` and the audit scripts pass the hero in `assets`; it is ignored unless the style asks for it.
- Building the plugin (`bun run build`) writes straight into Steam's plugin folder and restarts the live plugin.
