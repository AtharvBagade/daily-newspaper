import { fetchJson } from '../../../lib/fetch-json';
import type { AnyEdition } from '../types/any-edition';
import { checkVersion } from '../utils/schema-version';

export async function getEdition(date: string): Promise<AnyEdition> {
	return checkVersion<AnyEdition>(await fetchJson(`/editions/${date}.json`));
}
