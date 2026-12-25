import type { AnyEdition } from '../types/any-edition';
import { Edition as EditionV1 } from '../versions/v1/edition';

/** Renders an edition with the renderer for its schema version. */
export function Edition({ edition }: { edition: AnyEdition }) {
	switch (edition.schema_version) {
		case 1:
			return <EditionV1 edition={edition} />;
	}
}
