// Generates the app's TypeScript types from the JSON Schema the pipeline
// exports into schema/v<N>/. Shared by `npm run types` (writes the files) and
// the test that fails when they are out of date.
import { readdir, readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { compile } from 'json-schema-to-typescript';

const here = path.dirname(fileURLToPath(import.meta.url));
export const SCHEMA_ROOT = path.resolve(here, '../../schema');
export const TYPES_ROOT = path.resolve(here, '../src/types/generated');

/** Generated type files, keyed by their path relative to src/types/generated. */
export async function generateTypes() {
	const files = new Map();
	const versions = (await readdir(SCHEMA_ROOT)).filter((name) => /^v\d+$/.test(name)).sort();
	for (const version of versions) {
		const schemas = (await readdir(path.join(SCHEMA_ROOT, version))).filter((n) => n.endsWith('.json')).sort();
		for (const name of schemas) {
			const schema = JSON.parse(await readFile(path.join(SCHEMA_ROOT, version, name), 'utf8'));
			const source = `schema/${version}/${name}`;
			const ts = await compile(schema, schema.title, {
				bannerComment: `/* Generated from ${source} by \`npm run types\`. Do not edit. */`,
				additionalProperties: false,
				ignoreMinAndMaxItems: true,
			});
			files.set(`${version}/${name.replace(/\.json$/, '.ts')}`, ts);
		}
	}
	return files;
}
