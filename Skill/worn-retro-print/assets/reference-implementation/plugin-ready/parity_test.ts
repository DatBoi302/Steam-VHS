// bun run parity_test.ts [cacheDir] [taglines.json]   -- compares steamMeta.ts with the Python mapper on the cached corpus via py_dump.json (beside this file). Defaults assume the project root as cwd (Docs/Corpus/cache, Resources/taglines.json); in the delivery bundle pass `../examples/meta-cache ../taglines.json` if you want to run it there.
import { toCoverMeta } from './steamMeta';
import { readFileSync, readdirSync } from 'fs';
const cache = process.argv[2] || 'Docs/Corpus/cache'; const curated = JSON.parse(readFileSync(process.argv[3] || 'Resources/taglines.json', 'utf8')); const py = JSON.parse(readFileSync(new URL('./py_dump.json', import.meta.url), 'utf8'));
let bad = 0, n = 0;
for (const f of readdirSync(cache).filter((x) => x.endsWith('_details.json'))) {
	const id = parseInt(f.split('_')[0], 10); const rd = (s: string) => { try { return JSON.parse(readFileSync(`${cache}/${id}_${s}.json`, 'utf8')); } catch { return null; } };
	const got: any = toCoverMeta(id, rd('details'), rd('reviews'), rd('tags') || [], curated); const want = py[String(id)]; n++;
	for (const k of Object.keys(want)) { const a = JSON.stringify(got[k]), b = JSON.stringify(want[k]); if (a !== b) { bad++; console.log(id, k, '\n  ts:', a, '\n  py:', b); } }
}
console.log(`${n} apps, ${bad} field mismatches`);
