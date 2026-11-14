/**
 * Frontend glue sketch (reference, not compiled here). Flow for one game, all inside the plugin:
 *   1. metadata  : steamMeta.ts (appdetails + appreviews + GetItems tagids + cached GetTagList names)          -> CoverMeta
 *   2. source art: artwork.ts fetchOfficial(slot 'capsule', realAppId) already returns the 600x900 picture as base64 -> backend writes it to <plugin>/vhs_tmp/<id>_src.jpg
 *   3. render    : RPC `vhs_render([{id, capsule, out, meta, seed: appid, style: 'auto' | {family:'ribbon', ...}}])` -> backend/vhs_cover.lua -> sidecar -> PNG
 *   4. apply     : SetCustomArtworkForApp(target, b64(png), 'png', 0)   (type 0 = vertical capsule; artwork.ts applyOfficial / applySgdbPicture show the exact call + 'applied' bookkeeping)
 * Determinism: seed = real Steam appid -> the same game always gets the same cover; "Re-roll" = seed + n (store n per game). Pin parts with `style` ({family, profile, labels...}); the rest stays art-directed.
 */
import type { CoverMeta } from './steamMeta';
export type VhsStyle = 'auto' | Partial<{ family: string; profile: string; wear: number; frame: 'black' | 'cream'; spine: string; labels: string[]; band: string; board: boolean; wrap_mode: 'overlay' | 'extend'; serif: boolean; spine_tone: number; ground: string; stripes: string; grid: boolean; accent: [number, number, number]; invert: boolean; tear: boolean; read_down: boolean; duo: boolean }>;
export type VhsJob = { id: string; capsule: string; out: string; meta: CoverMeta; seed: number; style: VhsStyle };
export type VhsResult = { id: string; ok: boolean; out?: string; ms?: number; style?: Record<string, unknown>; error?: string };
declare const backend: { vhs_render(jobsJson: string): Promise<string> };   // Millennium generates `backend.<fn>` types after the first build; the Lua side must return json.encode({...})

export async function renderCovers(jobs: VhsJob[]): Promise<VhsResult[]> {
	const raw = await backend.vhs_render(JSON.stringify(jobs));              // RPC bridge JSON-parses bare scalars: Lua returns json.encode(results)
	return JSON.parse(raw) as VhsResult[];
}
