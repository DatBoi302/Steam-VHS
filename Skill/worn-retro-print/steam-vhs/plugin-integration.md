# Wiring into the Game Page Enhancer (Millennium) plugin (v2)

The authoritative documents ship with the engine; this file is the map. In this skill: [api-reference.md](api-reference.md) (every flag / field), [wiring-checklist.md](wiring-checklist.md) (the task list with acceptance tests), [INTEGRATION.md](INTEGRATION.md) (asset sources, SGDB policy), [PLUGIN-UX.md](PLUGIN-UX.md) (the UI), [CHANGES-v1-to-v2.md](CHANGES-v1-to-v2.md).

The shape:
1. **Gather** (frontend + backend): store metadata (`steamMeta.ts`), source capsule, logo (custom > SGDB > Steam), hero, icon, studio avatar; save sources to the plugin folder; never touch originals.
2. **Render** (backend Lua): write `jobs.json`, run `vhs/vhs_sidecar.exe --batch ... --result ... --progress ...` hidden (one process per batch, chunks of 12-24, poll progress), read results. Gallery = `variants: 8-12`.
3. **Apply**: `SetCustomArtworkForApp(target, b64(png), 'png', 0)` with the plugin's "applied" bookkeeping so Reset works.
4. **UI**: three preset selectors with All (Wear, Style / group, Busy-ness) built from `--options` -> `presets` + preview cards; an Advanced fold-out from `--options` -> `schema`; per-game `{seed, n, style, assets, version}`; data toggles = `meta_use`.
5. **Ship**: the `vhs/` folder (exe + `_internal` + `fonts` + `assets` + `Models` + `resources`) outside `resources/**`; `taglines.json`, `presets.json`, `studios/`.

Cautions: unsigned PyInstaller exes and antivirus; validate job paths; `pool` steers, `style` pins and wins; the same seed gives the same cover only for the same sidecar version; keep the metadata mapper's golden dump in sync (the title-split rule changed in v2).
