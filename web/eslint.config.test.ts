// Runs the import rules from docs/project-structure.md as part of `npm test`,
// and checks that they reject each kind of violation.

import { ESLint } from 'eslint';
import { describe, expect, it } from 'vitest';

const eslint = new ESLint({ cwd: import.meta.dirname });

async function problems(code: string, filePath: string): Promise<string[]> {
	const [result] = await eslint.lintText(code, { filePath });
	return result!.messages.map((m) => m.ruleId ?? m.message);
}

it('src/ follows the import rules', async () => {
	const results = await eslint.lintFiles(['src']);
	const errors = results.flatMap((r) => r.messages.map((m) => `${r.filePath}:${m.line} ${m.message}`));
	expect(errors).toEqual([]);
});

describe('the import rules', () => {
	it.each([
		['shared code importing a feature', 'src/lib/probe.ts', '../features/edition/api/get-edition'],
		['shared code importing the app layer', 'src/utils/probe.ts', '../app/app'],
		['a feature importing the app layer', 'src/features/edition/utils/probe.ts', '../../../app/app'],
	])('reject %s', async (_, filePath, from) => {
		expect(await problems(`import { x } from '${from}';\nexport { x };\n`, filePath)).toEqual([
			'import/no-restricted-paths',
		]);
	});

	it.each([
		['the app layer importing a feature', 'src/app/probe.ts', '../features/edition/api/get-edition'],
		['a feature importing shared code', 'src/features/edition/utils/probe.ts', '../../../utils/format'],
		['a feature importing itself', 'src/features/edition/utils/probe.ts', '../api/get-edition'],
	])('allow %s', async (_, filePath, from) => {
		expect(await problems(`import { x } from '${from}';\nexport { x };\n`, filePath)).toEqual([]);
	});
});
