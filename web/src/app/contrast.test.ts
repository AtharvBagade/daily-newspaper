// Checks the contrast table in design.md against umber's actual tokens, in
// both themes (Requirement 18.4: WCAG 2.1 AA for all text).

import { readFileSync } from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import edition from '../../public/editions/2026-11-30.json';

const tokensCss = readFileSync(
	path.resolve(__dirname, '../../node_modules/umber-react/dist/styles/tokens.css'),
	'utf8',
);

function tokens(selector: string): Record<string, string> {
	const block = tokensCss.match(new RegExp(`${selector.replace('.', '\\.')}\\{([^}]*)\\}`))?.[1];
	if (!block) throw new Error(`No ${selector} block in umber's tokens.css`);
	return Object.fromEntries([...block.matchAll(/--([\w-]+):\s*([^;]+)/g)].map((m) => [m[1], m[2]!.trim()]));
}

const light = tokens(':root');
const themes = { light, dark: { ...light, ...tokens('.dark') } };

function luminance(hex: string): number {
	const match = hex.match(/^#([0-9a-f]{3}|[0-9a-f]{6})$/i);
	if (!match) throw new Error(`Expected an opaque #rgb or #rrggbb colour, got ${hex}`);
	const full = match[1]!.length === 3 ? [...match[1]!].map((c) => c + c).join('') : match[1]!;
	const [r, g, b] = [0, 2, 4].map((i) => {
		const c = parseInt(full.slice(i, i + 2), 16) / 255;
		return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
	}) as [number, number, number];
	return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: string, b: string): number {
	const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x) as [number, number];
	return (hi + 0.05) / (lo + 0.05);
}

const pastelsUsed = [...new Set(edition.interests.map((i) => i.color))];

const pairs: Array<[text: string, background: string, needed: number]> = [
	['ink', 'surface', 4.5],
	['ink-2', 'surface', 4.5],
	['ink-3', 'paper', 4.5],
	['ink-3', 'surface', 4.5],
	['accent', 'surface', 4.5],
	['accent', 'paper', 4.5],
	['espresso', 'paper', 3],
	['espresso', 'surface', 3],
	['ink', 'paper', 4.5],
	...pastelsUsed.map((pastel): [string, string, number] => ['on-cat', pastel, 4.5]),
];

describe.each(Object.entries(themes))('%s theme', (_, theme) => {
	it.each(pairs)('--%s on --%s meets %s:1', (text, background, needed) => {
		expect(contrast(theme[text]!, theme[background]!)).toBeGreaterThanOrEqual(needed);
	});
});
