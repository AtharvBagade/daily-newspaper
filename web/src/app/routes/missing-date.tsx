import { dayMonth } from '../../utils/format';
import { Notice } from '../notice';

export function MissingDateRoute({ date }: { date: string }) {
	return (
		<Notice title={`There's no paper for ${dayMonth(date)}.`}>
			<a href="/">Read the latest paper</a>
		</Notice>
	);
}
