# Wiring the VHS engine into Game Page Enhancer

> **Plugin agent: start with `PLUGIN-AGENT-START-HERE.md`** (menu rebuild, module install, optional models) and `PLUGIN-FLAGS-FULL.md` (every flag, generated).

For the agent that owns `D:\Code Projects\Steam Plugins\Game Page Enhancer`. Everything here was built and tested in this folder; nothing was changed in the plugin.

## Decision: ship the engine as a frozen sidecar the Lua backend starts hidden
| Option | Verdict |
|---|---|
| Run Python in the plugin | Millennium's backend is **Lua** (LuaJIT). No Python, and users have none. |
| Port the engine to TypeScript canvas / WebGL | Possible, not done: the pixel model (numpy/opencv: blurs, Sobel, k-means, connected components, subtractive print + height-map lighting) and ~12 families of vector layout would be rewritten (~3k lines) and visually re-verified. Keep as the long-term path; the Python engine stays the visual reference ("golden") for it. |
| **Frozen sidecar** (`vhs_sidecar.exe`, PyInstaller onedir) | **Chosen.** Same pixels as the dev engine, no network, no Python needed, starts via the same `CreateProcessW` + `CREATE_NO_WINDOW` pattern `artwork.lua` already uses for curl (`run_hidden`). |

Measured (v2.0.0): ~1.1-1.3 s per cover warm, a 24-job batch on 4 workers in ~10 s. Build is ~195 MB on disk, **~94 MB zipped** (opencv, onnxruntime and four small ONNX models are most of it).

## What to copy
| From this folder | To |
|---|---|
| `Build\vhs_sidecar\` (run `pwsh Scipts\build_sidecar.ps1` to rebuild; contains `vhs_sidecar.exe`, `_internal\`, `fonts\`) | `<Steam>/millennium/plugins/dev.hudock.gamepageenhancer/vhs/` (**not** in `resources/**`, that is compiled into the plugin on every build; ship it as a first-run download / unzip, or let the user's installer drop it) |
| `plugin-ready/steamMeta.ts` | `frontend/` (pure functions, parity-tested: `bun run plugin-ready/parity_test.ts` -> 70 apps, 0 mismatches vs the Python mapper; v2 ported the new `split_title` rule) |
| `Plugin-Ready\vhs_cover.lua` | `backend/` (+ one RPC in `rpc_functions.lua`: `vhs_render(jobs_json) -> json.encode(results)`) |
| `Plugin-Ready\coverClient.ts` | reference for the frontend glue (not compiled) |

## Flow for one game (all inside the plugin)
1. **Metadata** `steamMeta.ts`: `appdetails` + `appreviews` (CORS-ok) + the tag NAMES. `storeMeta.ts` already fetches `IStoreBrowseService/GetItems` -> `tagids` (vote-ordered); names come from the key-less `IStoreService/GetTagList/v1/?language=english` (446 tags, verified; cache for weeks). The Python tool scraped names from the store page, which is not CORS-readable; ids -> names gives the same list.
2. **Source art** `artwork.ts` `fetchOfficial(capsule slot, realAppId)` already returns the 600x900 picture (hash-folder paths for 2024+ games included). Backend writes it to `vhs_tmp/<id>_src.jpg`. A custom capsule the user already set can be used too.
3. **Render** RPC -> `vhs_cover.lua` -> `vhs_sidecar.exe --batch jobs.json --result results.json --progress progress.json` -> PNG. One process per batch; `progress.json` is rewritten atomically after every job so the UI can poll (Millennium RPC is serial: do not block on a 100-game batch).
4. **Apply** `SteamClient.Apps.SetCustomArtworkForApp(target, b64(png), 'png', 0)` (0 = vertical capsule). Reuse `applySgdbPicture`'s bookkeeping (`getApplied` / `unmarkApplied`) so "Reset to official" keeps working. The 8 MiB RPC cap is irrelevant (PNG ~0.6-1.2 MB).

Determinism: `seed = real appid` -> same game, same cover, every time. Re-roll = store `n` per game and send `seed = appid + n`. Pinning: send `style: {family:'ribbon'}` (or any subset); missing keys are filled by the art director so partial pins stay varied.

## Sidecar protocol (`vhs_sidecar.exe`)
```
--version | --options | --presets  [--result f]  JSON (stdout, and the file when --result is given: a Lua caller that cannot capture stdout reads the file)
--job job.json [--result r.json]              one job
--batch jobs.json --result r.json [--progress p.json] [--workers N]
--serve                                       JSON-lines on stdin/stdout (long-running; not needed from Lua)
job    = { id, capsule, out, seed?, meta:{...}, meta_use?, assets?, pool?, style?:"auto"|{...}, variants? }   (full reference: API-REFERENCE.md)
result = { id, ok, out, ms, style:{...the style actually used...} }  |  { id, ok:false, error, trace }
```
`meta` keys: title, subtitle, dev, publisher, year, tags[], all_tags[], badge, slogan, rating, score ("97|CRITIC SCORE"), catno, runtime, emblem, appid (exactly `CoverMeta` in `steamMeta.ts`). `style` keys: see `Style` in `Scipts\vhs_engine.py` / `--options`. The returned `style` can be stored per game to make a cover exactly reproducible even after engine updates.

## Library size today (v2.0.0)
33 families in 6 groups, 5 wear profiles (mint, sealed, rental, sunned, basement) x continuous wear or the Pristine / Average / Poor bands, a pooled glyph library (Steam, VHS, Hi-Fi, Dolby, video-format marks), 27 UI controls. The authoritative lists are in `--options`; field-by-field reference: `API-REFERENCE.md`; what changed since v1.0.0: `CHANGES-v1-to-v2.md`; the step-by-step wiring list: `WIRING-CHECKLIST.md`.

## Cautions
- **No network, no console window, no writes outside the paths in the job.** Validate `capsule` / `out` are inside the plugin's own folders before calling (the sidecar trusts its caller).
- PyInstaller exes occasionally trip antivirus heuristics; onedir (used) is much better than onefile. Mention it in the README; code signing is the real fix.
- `board=True` (thick card stock) exists for future box-set / wide capsules; paper is the default (VHS sleeves are thin paper over plastic).
- The engine is capsule-only (600x900). Wide / hero / logo are out of scope until the capsule look is final.
- Not verified inside Steam: the Lua spawn path (`vhs_cover.lua` is a sketch against `artwork.lua`'s `run_hidden`; I did not touch the plugin), `SetCustomArtworkForApp` with a rendered PNG, behaviour on a machine without the VC++ runtime (PyInstaller bundles `ucrtbase`; python311.dll needs the standard VC runtime Steam itself installs).

## Logo / hero sources and the custom-logo override (added 2026-10-21)
The engine takes optional pictures in the job: `"assets": {"logo": "<abs path png>", "hero": "<abs path jpg/png>"}` (see `vhs_sidecar.py`). The plugin decides WHICH picture to hand over; priority for the LOGO:
1. **The user's own logo** for that game (Steam custom logo set through the plugin's Adjust-Logo / SteamGridDB browser: `steamloopback.host/customimages/<id>logo.png`, same-origin, readable). Always wins; it is what the user already chose to see on the game page. If the user picked a *different* logo for the VHS only, store it per game (`vhsLogo` in the plugin's key-value store) and send that path.
2. **SteamGridDB logo** chosen by the engine's policy (below) or by the user in the existing SteamGridDB browser (its "Logo" tab already lists `logos/steam/<appid>` items with style / score / author).
3. **Steam's own `logo.png`** (`cdn.akamai.steamstatic.com/steam/apps/<appid>/logo.png`, key-less; 42/50 test games).
4. none -> the engine typesets the title (font bank by mood).
HERO (title-free key art, used by collector / rental / colorspine / graphic families when a logo is printed): user-chosen SGDB hero > Steam `library_hero` (`GetItems.assets.library_hero`) > SGDB hero > capsule. The engine's `hero_ok` gate falls back to the capsule when the hero is flat / washed out / near-black.
Per-game override fields the plugin should expose in Page Settings: `Logo: Auto | Steam | SteamGridDB (pick) | My logo | Typeset`, `Logo style: Auto | Original colours | One colour | Accent`, `Title on cover: Logo | Text`.

### SteamGridDB selection policy (implemented in `Scipts\sgdb_assets.py`, port to TS in the plugin)
Request `logos/steam/<appid>?types=static&nsfw=false&humor=false&epilepsy=false` (and `heroes/...`), key = the user's (plugin Settings > API Keys). Sort key, first difference wins: language == English (the Peak test picked a Hebrew logo before this rule) > style `official` > `white` > `black` > `custom` > fewer "odd" notes (shadow, purple, edited, translated, fan, remake, glow...) > higher score > larger width (capped) > upvotes. Reject: nsfw / humor / epilepsy / animated / width < 200 / aspect ratio < .6 or > 9. Heroes: 1.7-3.4 aspect, width >= 1200, same language / notes / score ordering. Verified live on the 7 games with no Steam logo (Ball x Pit, Battlefield 6, Google Earth VR, Peak, Prototype, Skate, S.T.A.L.K.E.R. Clear Sky): all 7 got an official logo and a hero; Peak, BF6, Skate, Prototype, Stalker render correctly.
Caching: one list call + one download per asset per game, cached on disk; the plugin's `sgdb.lua` already caches 5 min and rests 1 min after a failure; keep the downloaded picture in `art_cache/` so a cover re-roll never re-downloads.
