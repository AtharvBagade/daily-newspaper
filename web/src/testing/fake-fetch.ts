import { readFileSync } from 'node:fs';
import path from 'node:path';
import { vi } from 'vitest';

const PUBLIC = path.resolve(__dirname, '../../public');

/** A response body, or an HTTP status to answer with instead. */
export type Served = unknown | { status: number };

export function readFixture(name: string): any {
	return JSON.parse(readFileSync(path.join(PUBLIC, name), 'utf8'));
}

/**
 * Stubs fetch to serve the fixture files in public/, with `overrides` taking
 * precedence by URL. Returns the stub so tests can inspect calls, and a gate
 * that holds every response until `release()` is called.
 */
export function stubFetch(overrides: Record<string, Served> = {}, { held = false } = {}) {
	let release = () => {};
	const gate = held ? new Promise<void>((resolve) => (release = resolve)) : Promise.resolve();

	const fetch = vi.fn(async (url: string) => {
		await gate;
		let body: Served;
		if (url in overrides) {
			body = overrides[url];
		} else {
			try {
				body = readFixture(url.replace(/^\//, ''));
			} catch {
				body = { status: 404 };
			}
		}
		if (body && typeof body === 'object' && 'status' in body && Object.keys(body).length === 1) {
			const { status } = body as { status: number };
			return new Response('', { status });
		}
		return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } });
	});
	vi.stubGlobal('fetch', fetch);
	return { fetch, release: () => release() };
}
