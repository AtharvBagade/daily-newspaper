// Decides what a URL shows by fetching editions.json and the edition JSON.

import { isIsoDate } from './copy';
import { type AnyEdition, isSupportedVersion, LATEST_VERSION } from './editions';
import type { EditionsIndex } from './types/v1/editions';

export type Page =
	| { kind: 'edition'; edition: AnyEdition; previous: string | null }
	| { kind: 'missing'; date: string }
	| { kind: 'no-editions'; readyTime: string }
	| { kind: 'newer-version' }
	| { kind: 'failed' };

class NotFound extends Error {}
class NewerVersion extends Error {}

async function getJson(url: string): Promise<unknown> {
	// no-cache revalidates, so a new day's editions.json is picked up at once.
	const response = await fetch(url, { cache: 'no-cache' });
	if (response.status === 404) throw new NotFound(url);
	if (!response.ok) throw new Error(`${url} answered ${response.status}`);
	return response.json();
}

function checkVersion<T>(data: unknown): T {
	const version = (data as { schema_version?: unknown } | null)?.schema_version;
	if (typeof version !== 'number') throw new Error('No schema_version');
	if (version > LATEST_VERSION) throw new NewerVersion();
	if (!isSupportedVersion(version)) throw new Error(`Unsupported schema_version ${version}`);
	return data as T;
}

const getIndex = async () => checkVersion<EditionsIndex>(await getJson('/editions.json'));
const getEdition = async (date: string) => checkVersion<AnyEdition>(await getJson(`/editions/${date}.json`));

/** The date a path asks for, or null for the latest edition. */
export function requestedDate(pathname: string): string | null {
	return pathname.match(/^\/(\d{4}-\d{2}-\d{2})\/?$/)?.[1] ?? null;
}

/** The edition before `date` in editions.json: its "Yesterday's paper" link. */
function previousDate(index: EditionsIndex, date: string): string | null {
	return index.editions.find((e) => e.date < date)?.date ?? null;
}

function errorPage(error: unknown): Page {
	return error instanceof NewerVersion ? { kind: 'newer-version' } : { kind: 'failed' };
}

export async function loadPage(pathname: string): Promise<Page> {
	const date = requestedDate(pathname);
	return date === null ? loadLatest() : loadDate(date);
}

async function loadLatest(): Promise<Page> {
	try {
		const index = await getIndex();
		const latest = index.editions[0];
		if (!latest) return { kind: 'no-editions', readyTime: index.ready_time };
		const edition = await getEdition(latest.date);
		return { kind: 'edition', edition, previous: previousDate(index, latest.date) };
	} catch (error) {
		return errorPage(error);
	}
}

async function loadDate(date: string): Promise<Page> {
	if (!isIsoDate(date)) return { kind: 'missing', date };
	const [index, edition] = await Promise.allSettled([getIndex(), getEdition(date)]);
	if (edition.status === 'rejected') {
		return edition.reason instanceof NotFound ? { kind: 'missing', date } : errorPage(edition.reason);
	}
	const previous = index.status === 'fulfilled' ? previousDate(index.value, date) : null;
	return { kind: 'edition', edition: edition.value, previous };
}
