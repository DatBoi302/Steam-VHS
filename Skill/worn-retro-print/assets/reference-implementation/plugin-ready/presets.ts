/**
 * Preset selectors (Wear / Style / Busy-ness, each with "all") -> the `pool` a job carries. Port of Scipts/presets.py `pool_for`.
 * Nothing is hard-coded: the catalogue comes from `vhs_sidecar --options` -> `presets` (copy in docs/presets.catalogue.json), so new families / groups / levels appear without a plugin release.
 */
export type WearPreset = { id: string; label: string; desc: string };
export type BusyPreset = { id: string; label: string; desc: string; range?: [number, number]; labels_max?: number; extras_mult?: number };
export type GroupPreset = { id: string; label: string; desc: string; families: string[] };
export type FamilyEntry = { id: string; label: string; group: string | null };
export type PresetCatalogue = { wear: WearPreset[]; busy: BusyPreset[]; groups: GroupPreset[]; families: FamilyEntry[]; style_all: { id: 'all'; label: string; desc: string } };
export type Selection = { wear?: string; style?: string; busy?: string };           // missing / 'all' = leave that key out (random)
export type Pool = { band?: string; families?: string[]; busy?: [number, number]; labels_max?: number; extras_mult?: number };

export function poolFor(cat: PresetCatalogue, sel: Selection): Pool {
	const pool: Pool = {};
	if (sel.wear && sel.wear !== 'all') {
		if (!cat.wear.some((w) => w.id === sel.wear)) throw new Error(`unknown wear preset ${sel.wear}`);
		pool.band = sel.wear;
	}
	if (sel.style && sel.style !== 'all') {
		const g = cat.groups.find((x) => x.id === sel.style);
		pool.families = g ? [...g.families] : [sel.style];                              // a group id = its member families; anything else = that single family
	}
	if (sel.busy && sel.busy !== 'all') {
		const b = cat.busy.find((x) => x.id === sel.busy);
		if (!b || !b.range) throw new Error(`unknown busy preset ${sel.busy}`);
		pool.busy = [b.range[0], b.range[1]];
		if (b.labels_max != null) pool.labels_max = b.labels_max;
		if (b.extras_mult != null) pool.extras_mult = b.extras_mult;
	}
	return pool;
}

/** the preview card manifest (preview-cards/manifest.json): every card carries the preset it stands for and the exact pool */
export type PreviewCard = { id: string; kind: 'wear' | 'busy' | 'family' | 'group' | 'surprise'; label: string; file: string; thumb: string; preset: Selection; pool: Pool; family?: string; game?: string; primary?: boolean };
/** cards of one kind; for 'wear' pass the family folder you want (default: the primary one, `poster`) */
export function cardsFor(cards: PreviewCard[], kind: PreviewCard['kind'], wearFamily?: string): PreviewCard[] {
	return cards.filter((c) => c.kind === kind && (kind !== 'wear' || (wearFamily ? c.family === wearFamily : !!c.primary)));
}
