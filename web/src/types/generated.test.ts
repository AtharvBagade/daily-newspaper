import { readFileSync } from 'node:fs';
import path from 'node:path';
import { expect, it } from 'vitest';
import { generateTypes, TYPES_ROOT } from '../../scripts/schema-types.mjs';

it('generated types match schema/', async () => {
	const files: Map<string, string> = await generateTypes();
	expect(files.size).toBeGreaterThan(0);
	for (const [relative, expected] of files) {
		const actual = readFileSync(path.join(TYPES_ROOT, relative), 'utf8');
		expect(actual, `src/types/generated/${relative} is out of date; run \`npm run types\``).toBe(expected);
	}
});
