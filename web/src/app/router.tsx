// Decides what a URL shows. There is no client-side routing: moving between
// editions is a full page load, so the path is read once.

import { getEdition } from '../features/edition/api/get-edition';
import { getEditionsIndex, previousDate } from '../features/edition/api/get-editions-index';
import type { AnyEdition } from '../features/edition/types/any-edition';
import { NewerVersionError } from '../features/edition/utils/schema-version';
import { NotFoundError } from '../lib/fetch-json';
import { isIsoDate } from '../utils/format';

export type Route =
	| { kind: 'edition'; edition: AnyEdition; previous: string | null }
	| { kind: 'missing-date'; date: string }
	| { kind: 'no-editions'; readyTime: string }
	| { kind: 'newer-version' }
	| { kind: 'load-failed' };

/** The date a path asks for, or null for the latest edition. */
export function requestedDate(pathname: string): string | null {
	return pathname.match(/^\/(\d{4}-\d{2}-\d{2})\/?$/)?.[1] ?? null;
}

export async function resolveRoute(pathname: string): Promise<Route> {
	const date = requestedDate(pathname);
	return date === null ? latestEdition() : datedEdition(date);
}

function errorRoute(error: unknown): Route {
	return error instanceof NewerVersionError ? { kind: 'newer-version' } : { kind: 'load-failed' };
}

async function latestEdition(): Promise<Route> {
	try {
		const index = await getEditionsIndex();
		const latest = index.editions[0];
		if (!latest) return { kind: 'no-editions', readyTime: index.ready_time };
		const edition = await getEdition(latest.date);
		return { kind: 'edition', edition, previous: previousDate(index, latest.date) };
	} catch (error) {
		return errorRoute(error);
	}
}

async function datedEdition(date: string): Promise<Route> {
	if (!isIsoDate(date)) return { kind: 'missing-date', date };
	const [index, edition] = await Promise.allSettled([getEditionsIndex(), getEdition(date)]);
	if (edition.status === 'rejected') {
		return edition.reason instanceof NotFoundError ? { kind: 'missing-date', date } : errorRoute(edition.reason);
	}
	const previous = index.status === 'fulfilled' ? previousDate(index.value, date) : null;
	return { kind: 'edition', edition: edition.value, previous };
}
