import { fetchJson } from '../../../lib/fetch-json';
import type { EditionsIndex } from '../../../types/generated/v1/editions';
import { checkVersion } from '../utils/schema-version';

export async function getEditionsIndex(): Promise<EditionsIndex> {
	return checkVersion<EditionsIndex>(await fetchJson('/editions.json'));
}

/** The edition before `date` in editions.json: its "Yesterday's paper" link. */
export function previousDate(index: EditionsIndex, date: string): string | null {
	return index.editions.find((e) => e.date < date)?.date ?? null;
}
