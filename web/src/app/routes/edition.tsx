import { Edition } from '../../features/edition/components/edition';
import type { AnyEdition } from '../../features/edition/types/any-edition';

export function EditionRoute({ edition }: { edition: AnyEdition }) {
	return <Edition edition={edition} />;
}
