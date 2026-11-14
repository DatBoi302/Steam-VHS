# Reference implementation (VHS / Steam engine v2.0.0)
Working code the skill was distilled from, copied as-is (paths inside assume the original project layout: `Scipts/`, `Assets/glyphs`, `Resources/fonts` for OFL fonts, `Models/`, `Docs/Corpus`). Not a library: read it for patterns.
- **Engine**: `vhs_engine.py` (render, 33 family builders, wear stack + plastic film, art director, post-passes, style schema), `presets.py` (wear bands / busy levels / groups / catalogue), `constraints.py` (registry + lint), `art_styles.py` (ink print, dot matrix, title overlay), `stickers.py`, `logo_engine.py`, `extend_lab.py` (canvas extension), `depth_fx.py`
- **Models**: `vhs_models.py` (MI-GAN title paint-out, U-2-Netp subject), `vhs_scan.py` (YuNet faces, PP-OCR title boxes). Model files are not included (see the project's `Models/README.md`)
- **Sidecar**: `vhs_sidecar.py` (JSON protocol), `build_sidecar.ps1` (PyInstaller recipe), `exe_parity.py` (frozen vs source parity), `make_delivery.py` + `make_api_doc.py` (hand-off bundle, generated API reference), `dump_meta_parity.py`
- **Data**: `steam_meta.py` (store metadata mapping), `sgdb_assets.py` (SteamGridDB), `game_assets.py`, `fetch_ref55.py`, `ref55.py`, `card_games.py`
- **Critique tooling**: `review_sheet.py`, `preview.py`, `lintrun.py`, `bench.py`, `rebaseline.py`, `lprof.py`, `corpus.py`, `gallery.py`, `make_preview_cards.py`
- **Glyphs**: `build_glyphs.py`, `build_glyphs_extra.py`, `glyphs/manifest.json` (the PNGs are rebuilt from SVG / bitmaps)
- `plugin-ready/` TypeScript (metadata mapper + parity test, job / result types, preset `poolFor`) and the Lua launcher; `resources/` bundle presets and curated real taglines
Fonts (OFL / Apache) come from google/fonts: Bebas Neue, Barlow Condensed, Archivo Black, Michroma, Lilita One, Creepster, Special Elite, Montserrat, Orbitron, Lato, Cinzel, Oswald, Rajdhani, Caveat and a few more.
