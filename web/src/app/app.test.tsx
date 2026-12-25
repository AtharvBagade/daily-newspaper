import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { App } from './app';
import { readFixture, stubFetch } from '../testing/fake-fetch';

afterEach(() => {
	cleanup();
	vi.unstubAllGlobals();
	document.documentElement.classList.remove('dark');
	document.title = '';
});

async function renderPage(pathname: string) {
	const view = render(<App pathname={pathname} />);
	await waitFor(() => expect(screen.getByRole('main')).toHaveAttribute('aria-busy', 'false'));
	return view;
}

const storyArticles = () => screen.getAllByRole('article');
const story = (rank: number) => storyArticles()[rank - 1]!;

describe.each(['light', 'dark'])('the fixture edition in the %s theme', (theme) => {
	it('renders the whole page', async () => {
		document.documentElement.classList.toggle('dark', theme === 'dark');
		stubFetch();
		const { container } = await renderPage('/2026-11-30/');

		expect(document.documentElement.classList.contains('dark')).toBe(theme === 'dark');
		expect(container).toMatchSnapshot();
	});
});

describe('the edition page', () => {
	it('shows the date as the only h1 and sets the page title', async () => {
		stubFetch();
		await renderPage('/2026-11-30/');

		const headings = screen.getAllByRole('heading', { level: 1 });
		expect(headings).toHaveLength(1);
		expect(headings[0]).toHaveTextContent('Monday, 30 November');
		expect(document.title).toBe('Monday, 30 November · Daily Newspaper');
	});

	it('writes the editor line and one badge per interest that appears today', async () => {
		stubFetch();
		await renderPage('/2026-11-28/');

		const hero = screen.getByRole('region', { name: 'Saturday, 28 November' });
		expect(hero).toHaveTextContent(
			'Today leans toward Databases. Three stories from 389 posts on Hacker News, GitHub, and Lobsters, ready at 7:00 am.',
		);
		const badges = [...hero.querySelectorAll('.tu-badge')].map((b) => b.textContent);
		expect(badges).toEqual(['LLM internals', 'Databases']);
	});

	it('sets stories by tier: h2 with margin notes for A and B, h3 in a grid for C', async () => {
		stubFetch();
		await renderPage('/2026-11-30/');

		const [large, small] = screen.getAllByRole('list').filter((l) => l.tagName === 'OL');
		expect(within(large!).getAllByRole('heading', { level: 2 })).toHaveLength(4);
		expect(within(small!).getAllByRole('heading', { level: 3 })).toHaveLength(4);
		expect(small).toHaveAttribute('start', '5');
		expect(screen.queryAllByRole('heading', { level: 2 }).map((h) => h.textContent)).not.toContain('Tier');

		const leadRow = large!.querySelector('li')!;
		expect(leadRow.querySelector('.score')).toHaveTextContent('10 / 10');
		expect(leadRow.querySelector('.story--lead')).not.toBeNull();
		expect(within(story(5)).getByText('6 / 10.')).toBeInTheDocument();
	});

	it('colours each card by its matched interest', async () => {
		stubFetch();
		await renderPage('/2026-11-30/');

		expect(story(1)).toHaveAttribute('data-cat', 'lavender');
		expect(story(6)).toHaveAttribute('data-cat', 'apricot');
	});

	it('shows images only where the source had one', async () => {
		stubFetch();
		await renderPage('/2026-11-30/');

		expect(within(story(1)).getByRole('img')).toHaveAttribute(
			'alt',
			'Diagram of key and value tensors stacked per layer',
		);
		expect(within(story(3)).queryByRole('img')).toBeNull();
		expect(screen.getAllByRole('img')).toHaveLength(4);
	});

	it('marks discussion-only summaries and hedges or drops their source link', async () => {
		stubFetch();
		await renderPage('/2026-11-30/');

		expect(within(story(3)).getByText('Summarized from the comments')).toBeInTheDocument();
		expect(within(story(3)).getByRole('link', { name: 'Open the original link' })).toHaveAttribute(
			'href',
			'https://example.org/papers/draft-verify.pdf',
		);
		expect(within(story(1)).queryByText('Summarized from the comments')).toBeNull();

		// An Ask HN thread has no link of its own: the title opens the discussion.
		const askHn = story(7);
		expect(within(askHn).getByRole('link', { name: /Engineers compare/ })).toHaveAttribute(
			'href',
			'https://news.ycombinator.com/item?id=41000007',
		);
		expect(within(askHn).queryByRole('link', { name: /^(Read|View|Open)/ })).toBeNull();
	});

	it('writes the source line, original title, tags and links', async () => {
		stubFetch();
		await renderPage('/2026-11-30/');

		const gocache = story(2);
		expect(within(gocache).getByText('On GitHub, 1,240 new stars today, and on Hacker News')).toBeInTheDocument();
		expect(within(gocache).getByText('Posted as “Show HN: Gocache – a lock-free LRU for Go”')).toBeInTheDocument();
		expect(within(within(gocache).getByRole('list', { name: 'Tags' })).getAllByRole('listitem')).toHaveLength(4);
		expect(within(gocache).getAllByRole('link').map((a) => a.textContent)).toEqual([
			'Gocache adds a lock-free sharded LRU to Go with zero allocations per lookup',
			'View the repository',
			'96 comments and 318 points on Hacker News',
		]);
	});

	it('names the failed source in a status notice', async () => {
		stubFetch();
		await renderPage('/2026-11-30/');

		const notice = screen.getByRole('status');
		expect(within(notice).getByText('Source unavailable')).toBeInTheDocument();
		expect(within(notice).getByText(/^Lobsters didn't/)).toHaveTextContent(
			"Lobsters didn't respond after three attempts, so today's paper uses Hacker News and GitHub only.",
		);
	});

	it('shows no failure notice when every source responded', async () => {
		stubFetch();
		await renderPage('/2026-11-28/');

		expect(screen.queryByRole('status')).toBeNull();
	});

	it('ends with the footer', async () => {
		stubFetch();
		await renderPage('/2026-11-30/');

		expect(screen.getByRole('main').lastElementChild).toHaveTextContent(
			"The closer a story matches what you follow, the bigger it's set. Stories scoring under 4 were left out.",
		);
	});
});

describe('routing and loading', () => {
	it('shows the latest edition at the root', async () => {
		const { fetch } = stubFetch();
		await renderPage('/');

		expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Monday, 30 November');
		expect(fetch.mock.calls.map(([url]) => url)).toEqual(['/editions.json', '/editions/2026-11-30.json']);
	});

	it('links "Yesterday\'s paper" to the next entry in editions.json, skipping missing days', async () => {
		stubFetch();
		await renderPage('/2026-11-30/');

		expect(screen.getByRole('link', { name: "Yesterday's paper" })).toHaveAttribute('href', '/2026-11-28/');
	});

	it('has no "Yesterday\'s paper" link on the oldest edition', async () => {
		stubFetch();
		await renderPage('/2026-11-28');

		expect(screen.queryByRole('link', { name: "Yesterday's paper" })).toBeNull();
	});

	it('fetches editions.json and a dated edition in parallel', async () => {
		const { fetch, release } = stubFetch({}, { held: true });
		render(<App pathname="/2026-11-30/" />);

		await waitFor(() => expect(fetch).toHaveBeenCalledTimes(2));
		expect(fetch.mock.calls.map(([url]) => url).sort()).toEqual(['/editions.json', '/editions/2026-11-30.json']);
		release();
		await waitFor(() => expect(screen.getByRole('main')).toHaveAttribute('aria-busy', 'false'));
	});

	it('marks the page busy while loading, with the frame drawn', async () => {
		const { release } = stubFetch({}, { held: true });
		render(<App pathname="/" />);

		expect(screen.getByRole('main')).toHaveAttribute('aria-busy', 'true');
		expect(screen.getByRole('banner')).toHaveTextContent('Daily Newspaper');
		release();
		await waitFor(() => expect(screen.getByRole('main')).toHaveAttribute('aria-busy', 'false'));
	});

	it('says when a date has no paper and links to the latest', async () => {
		stubFetch();
		await renderPage('/2026-11-29/');

		expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent("There's no paper for 29 November.");
		expect(screen.getByRole('link', { name: 'Read the latest paper' })).toHaveAttribute('href', '/');
		expect(document.title).toBe('Daily Newspaper');
	});

	it('treats an impossible date as missing without fetching it', async () => {
		const { fetch } = stubFetch();
		await renderPage('/2026-02-30/');

		expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent("There's no paper for");
		expect(fetch).not.toHaveBeenCalled();
	});

	it('says when there are no editions yet', async () => {
		stubFetch({ '/editions.json': { ...readFixture('editions.json'), editions: [] } });
		await renderPage('/');

		expect(screen.getByRole('main')).toHaveTextContent('No editions yet.The first one will be ready at 7:00 am.');
	});

	it.each([
		['/', { '/editions.json': { status: 500 } }],
		['/', { '/editions/2026-11-30.json': { status: 404 } }],
		['/2026-11-30/', { '/editions/2026-11-30.json': { status: 503 } }],
		['/2026-11-30/', { '/editions/2026-11-30.json': { schema_version: 0 } }],
	])('says when %s could not be loaded', async (pathname, overrides) => {
		stubFetch(overrides);
		await renderPage(pathname);

		expect(screen.getByRole('main')).toHaveTextContent(
			"The paper couldn't be loaded.Check that the newspaper service is running, then reload.",
		);
	});

	it('still shows a dated edition when editions.json fails, without a back link', async () => {
		stubFetch({ '/editions.json': { status: 500 } });
		await renderPage('/2026-11-30/');

		expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Monday, 30 November');
		expect(screen.queryByRole('link', { name: "Yesterday's paper" })).toBeNull();
	});
});

describe('schema versions', () => {
	it('asks for a newer reader when an edition is newer than the app', async () => {
		stubFetch({ '/editions/2026-11-30.json': { ...readFixture('editions/2026-11-30.json'), schema_version: 2 } });
		await renderPage('/2026-11-30/');

		expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(
			'This edition needs a newer version of the reader.',
		);
	});

	it('asks for a newer reader when editions.json is newer than the app', async () => {
		stubFetch({ '/editions.json': { ...readFixture('editions.json'), schema_version: 2 } });
		await renderPage('/');

		expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(
			'This edition needs a newer version of the reader.',
		);
	});
});
