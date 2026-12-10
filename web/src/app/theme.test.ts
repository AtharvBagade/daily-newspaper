// Runs the inline theme script from index.html against each setting.

import { readFileSync } from 'node:fs';
import path from 'node:path';
import { afterEach, describe, expect, it, vi } from 'vitest';

const html = readFileSync(path.resolve(__dirname, '../../index.html'), 'utf8');
const inlineScript = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1]).join('\n');

declare global {
	interface Window {
		NEWSPAPER_THEME?: string;
	}
}

function fakeColorScheme(prefersDark: boolean) {
	const listeners: Array<() => void> = [];
	const query = {
		matches: prefersDark,
		addEventListener: (_: string, listener: () => void) => listeners.push(listener),
	};
	vi.stubGlobal(
		'matchMedia',
		vi.fn(() => query),
	);
	return {
		change(dark: boolean) {
			query.matches = dark;
			listeners.forEach((listener) => listener());
		},
	};
}

function runThemeScript(theme: string | undefined) {
	window.NEWSPAPER_THEME = theme;
	new Function(inlineScript)();
}

const isDark = () => document.documentElement.classList.contains('dark');

afterEach(() => {
	vi.unstubAllGlobals();
	document.documentElement.classList.remove('dark');
	delete window.NEWSPAPER_THEME;
});

describe('theme script', () => {
	it('loads theme.js in <head> before the inline script', () => {
		const head = html.slice(0, html.indexOf('</head>'));
		expect(head.indexOf('<script src="/theme.js"></script>')).toBeGreaterThan(-1);
		expect(head.indexOf('<script src="/theme.js">')).toBeLessThan(head.indexOf('<script>'));
	});

	it.each([
		['light', true, false],
		['dark', false, true],
	])('always uses %s, whatever the system prefers', (theme, prefersDark, expected) => {
		const scheme = fakeColorScheme(prefersDark);
		runThemeScript(theme);
		expect(isDark()).toBe(expected);
		scheme.change(!prefersDark);
		expect(isDark()).toBe(expected);
	});

	it.each(['system', undefined])('follows the system preference, and its changes, for %s', (theme) => {
		const scheme = fakeColorScheme(true);
		runThemeScript(theme);
		expect(isDark()).toBe(true);
		scheme.change(false);
		expect(isDark()).toBe(false);
		scheme.change(true);
		expect(isDark()).toBe(true);
	});
});
