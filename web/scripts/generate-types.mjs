import { mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { generateTypes, TYPES_ROOT } from './schema-types.mjs';

for (const [relative, ts] of await generateTypes()) {
	const target = path.join(TYPES_ROOT, relative);
	await mkdir(path.dirname(target), { recursive: true });
	await writeFile(target, ts);
	console.log(path.relative(process.cwd(), target));
}
