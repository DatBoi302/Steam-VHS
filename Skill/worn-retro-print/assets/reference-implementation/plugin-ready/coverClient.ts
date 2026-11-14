/**
 * Frontend glue sketch (reference, not compiled here). Flow for one game, all inside the plugin:
 *   1. metadata  : steamMeta.ts (appdetails + appreviews + GetItems tagids + cached GetTagList names)          -> CoverMeta
 *   2. source art: artwork.ts fetchOfficial(slot 'capsule', realAppId) -> backend writes it to <plugin>/vhs_tmp/<id>_src.jpg ; optional hero / logo / icon / studio avatar files (assets)
 *   3. render    : RPC `vhs_render(jobs)` -> backend/vhs_cover.lua -> sidecar --batch -> PNGs ; poll `vhs_progress()`
 *   4. apply     : SetCustomArtworkForApp(target, b64(png), 'png', 0)   (0 = vertical capsule; reuse artwork.ts applied-bookkeeping so Reset works)
 * Determinism: seed = real appid -> same game, same cover (per sidecar version); Re-roll = seed + n. Presets (poolFor) steer, `style` pins; pins win.
 * Full field reference: docs/API-REFERENCE.md. Types below mirror it (v2.0.0).
 */
import type { CoverMeta } from './steamMeta';
import type { Pool } from './presets';

export type VhsStyle = 'auto' | Partial<{
	family: string; profile: string; wear: number; frame: 'black' | 'cream'; spine: string; labels: string[]; band: string; board: boolean; wrap_mode: 'overlay' | 'extend'; serif: boolean; spine_tone: number;
	ground: string; stripes: string; grid: boolean; accent: [number, number, number]; invert: boolean; tear: boolean; read_down: boolean; duo: boolean;
	busy: number; spine_match: 'match' | 'contrast'; cutout: 'none' | 'face' | 'spine'; mirror: boolean; layout: 'frame' | 'full'; art_source: 'hero' | 'capsule'; logo_title: boolean; logo_mode: string;
	lockup: string; grade: string; motif: string; spine_style: 'black' | 'art' | 'glass'; spine_thumb: boolean; emblem_src: string; round_window: boolean;
}>;
export type VhsAssets = Partial<Record<'hero' | 'logo' | 'icon' | 'studio_avatar' | 'studio_logo', string>>;
export type MetaUse = Array<'subtitle' | 'developer' | 'publisher' | 'year' | 'tags' | 'rating' | 'score' | 'badge' | 'tagline' | 'runtime'>;
export type VhsPool = Pool & { profiles?: string[]; wear?: [number, number]; labels?: string[]; frames?: string[] };
export type VhsJob = { id: string; capsule: string; out: string; meta: CoverMeta; seed: number; style?: VhsStyle; pool?: VhsPool; assets?: VhsAssets; meta_use?: MetaUse; variants?: number };
export type VhsResult = { id: string; ok: boolean; out?: string; ms?: number; style?: Record<string, unknown>; lint?: Array<Record<string, unknown>>; error?: string; trace?: string };
export type VhsProgress = { done: number; total: number };

declare const backend: { vhs_render(jobsJson: string): Promise<string>; vhs_progress(): Promise<string>; vhs_options(): Promise<string> };   // Millennium generates `backend.<fn>` types after the first build; the Lua side must return json.encode({...})

/** blocks until the batch is done: chunk to <= 12-24 jobs and poll progress() from the UI */
export async function renderCovers(jobs: VhsJob[]): Promise<VhsResult[]> { return JSON.parse(await backend.vhs_render(JSON.stringify(jobs))) as VhsResult[]; }
export async function progress(): Promise<VhsProgress | null> { const r = JSON.parse(await backend.vhs_progress()); return r || null; }
/** once at startup (cache it): families, value lists, UI schema, preset catalogue (-> presets.ts poolFor) */
export async function loadOptions(): Promise<any> { return JSON.parse(await backend.vhs_options()); }
