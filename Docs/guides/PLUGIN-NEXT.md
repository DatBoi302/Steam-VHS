# Plugin agent: work list from live testing (2026-11-26)
For the agent working in `D:\Code Projects\Steam Plugins\Game Page Enhancer\plugins\game-page-enhancer`. The engine side is done and installed (sidecar 3.0.0). Live-test codes refer to `Docs/LiveTest-Issues.md`.

## 1. LT7: "Surprise me" bug
Pressing **Surprise me** turns on one specific random style family in the Tune menu. It should leave the family unpinned, so the engine's art director picks (style `auto`, no `pool.families`), or else roll a fresh pick for every cover. Check `frontend/stylizer*.ts*` and `presetArt.ts`.

## 2. LT8: optional models download (NOT built yet; nothing in the plugin mentions models)
The base zip ships the small models. These two are optional extras the user opts into:

| File | Size | What it adds | Without it |
|---|---|---|---|
| `birefnet_lite_fp16.onnx` | 109 MB | "Best (slow)" character cut-out | the standard cut-out (U-2-Netp) |
| `lama_fp32.onnx` | 198 MB | better paint-out of large title holes | MI-GAN fill |

- Install location: `<plugin>/vhs/Models/`. The engine finds them by file name, with no setting needed.
- What is installed: `vhs_sidecar --options --for-job job.json` reports it in `for_job.facts.models` (`cutout_best`, `fill_lama`, `fill_in_use`, `roles`).
- RAM: with both models installed a batch worker peaks at about 1.4 GB. The sidecar already caps workers by free RAM; the UI only needs to tell the user that the models make covers slower and use more memory.
- Full model facts: `Docs/guides/MODELS-HANDOFF.md`. The UI is a toggle / download button in the Stylizer settings that fetches each file (size + SHA-256 check, like the main zip) into `vhs/Models/`.
- **The installer must keep `vhs/Models/*.onnx` across a reinstall**, the same way it keeps `resources/studios`.

## 3. New flags since the 2.0.3 install
Every caller-visible change since 2026-11-06 is a dated row in `Docs/guides/FLAGS-AND-CONTROLS.md` section 0. Read the rows from 2026-11-07 on and wire the ones whose last column says what the plugin must do. All of them are additive, so the old UI keeps working.

## 4. Release info (`backend/vhs.lua` `RELEASE`)
It still says 2.0.3. When a 3.0.0 zip is published, set `version`, `url`, `size` and `sha`. The zip comes from `Build/vhs_sidecar` without the optional models.

## 5. Last, vanity: regenerate the preview cards (`vhs/cards`)
Regenerate them with the new engine once the UI is settled.

## Notes
- The ribbon text comes from `meta.badge`, which the plugin sends as "1 PLAYER" on every job. The engine now prints it only some of the time (otherwise NEW RELEASE). Sending a real store badge when one exists (e.g. "CO-OP", "FREE TO PLAY") gives better covers.
- Dev install path for local builds: `pwsh Scipts/dev/install_to_steam.ps1 -WithDevModels` (in the stylizer repo).
  - Backups: `vhs.keep` holds the original install and is never touched; `vhs.bak` holds the last build.
