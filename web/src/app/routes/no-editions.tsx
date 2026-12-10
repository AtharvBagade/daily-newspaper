import { clockTime } from '../../utils/format';
import { Notice } from '../notice';

export function NoEditionsRoute({ readyTime }: { readyTime: string }) {
	return <Notice title="No editions yet.">The first one will be ready at {clockTime(readyTime)}.</Notice>;
}
