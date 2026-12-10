import { Notice } from '../notice';

export function LoadFailedRoute() {
	return (
		<Notice title="The paper couldn't be loaded.">Check that the newspaper service is running, then reload.</Notice>
	);
}
