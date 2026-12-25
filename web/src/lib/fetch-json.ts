export class NotFoundError extends Error {}

/** GETs a JSON file, throwing NotFoundError on 404 and Error on any other failure. */
export async function fetchJson(url: string): Promise<unknown> {
	// no-cache revalidates, so a new day's files are picked up at once.
	const response = await fetch(url, { cache: 'no-cache' });
	if (response.status === 404) throw new NotFoundError(url);
	if (!response.ok) throw new Error(`${url} answered ${response.status}`);
	return response.json();
}
