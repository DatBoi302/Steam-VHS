// bun run Plugin-Ready/parity_test.ts   -- compares steamMeta.ts with the Python mapper on the cached corpus (Docs/Corpus/cache) via py_dump.json
import { toCoverMeta } from './steamMeta';
import { readFileSync, readdirSync } from 'fs';
const cache = 'Docs/Corpus/cache'; const curated = JSON.parse(readFileSync('Resources/taglines.json', 'utf8')); const py = JSON.parse(readFileSync('Plugin-Ready/py_dump.json', 'utf8'));
let bad = 0, n = 0;
for (const f of readdirSync(cache).filter((x) => x.endsWith('_details.json'))) {
	const id = parseInt(f.split('_')[0], 10); const rd = (s: string) => { try { return JSON.parse(readFileSync(`${cache}/${id}_${s}.json`, 'utf8')); } catch { return null; } };
	const got: any = toCoverMeta(id, rd('details'), rd('reviews'), rd('tags') || [], curated); const want = py[String(id)]; n++;
	for (const k of Object.keys(want)) { const a = JSON.stringify(got[k]), b = JSON.stringify(want[k]); if (a !== b) { bad++; console.log(id, k, '\n  ts:', a, '\n  py:', b); } }
}
console.log(`${n} apps, ${bad} field mismatches`);
