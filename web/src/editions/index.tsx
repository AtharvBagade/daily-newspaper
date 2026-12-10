// Every edition schema version the reader can render. Old versions stay here
// after a redesign so earlier editions remain readable (Requirement 13.5).

import type { Edition as EditionV1Data } from '../types/v1/edition';
import { Edition as EditionV1 } from './v1/Edition';

export type AnyEdition = EditionV1Data;

export const LATEST_VERSION = 1;

export function renderEdition(edition: AnyEdition) {
	switch (edition.schema_version) {
		case 1:
			return <EditionV1 edition={edition} />;
	}
}

export function isSupportedVersion(version: number): boolean {
	return Number.isInteger(version) && version >= 1 && version <= LATEST_VERSION;
}
