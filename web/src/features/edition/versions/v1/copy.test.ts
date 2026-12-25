import { describe, expect, it } from 'vitest';
import edition from '../../../../../public/editions/2026-11-30.json';
import type { Edition, Story } from '../../../../types/generated/v1/edition';
import { discussionLinkText, editorLine, failureNotice, footer, sourceLine, sourceLinkLabel, tier } from './copy';

const fixture = edition as Edition;
const story = (rank: number): Story => fixture.stories[rank - 1]!;
const withChanges = (changes: Partial<Edition>): Edition => ({ ...fixture, ...changes });

describe('tier', () => {
	it.each([
		[10, 'a'],
		[9, 'a'],
		[8, 'b'],
		[7, 'b'],
		[6, 'c'],
		[0, 'c'],
	])('puts %i in tier %s', (relevance, expected) => expect(tier(relevance)).toBe(expected));
});

describe('editorLine', () => {
	it('names the lean and counts stories, posts and responding sources', () => {
		expect(editorLine(fixture)).toBe(
			'Today leans toward Go and systems and LLM internals. ' +
				'Eight stories from 412 posts on Hacker News and GitHub, ready at 7:00 am.',
		);
	});

	it('leaves out the lean when there is none', () => {
		expect(editorLine(withChanges({ lean: [], stories: fixture.stories.slice(0, 1) }))).toBe(
			'One story from 412 posts on Hacker News and GitHub, ready at 7:00 am.',
		);
	});

	it('names every source when none failed', () => {
		expect(editorLine(withChanges({ failed_sources: [], lean: ['Databases'] }))).toBe(
			'Today leans toward Databases. Eight stories from 412 posts on Hacker News, GitHub, and Lobsters, ready at 7:00 am.',
		);
	});
});

describe('failureNotice', () => {
	it('names the source, its attempts and the sources used', () => {
		expect(failureNotice(fixture.failed_sources[0]!, fixture)).toBe(
			"Lobsters didn't respond after three attempts, so today's paper uses Hacker News and GitHub only.",
		);
	});

	it('uses the singular for one attempt', () => {
		const failed = { name: 'Lobsters', attempts: 1 };
		expect(failureNotice(failed, withChanges({ failed_sources: [failed] }))).toMatch(/after one attempt,/);
	});
});

describe('sourceLine', () => {
	it('names discussion sources', () => {
		expect(sourceLine(story(1))).toBe('On Hacker News');
		const twoSources = {
			...story(1),
			discussions: [
				...story(1).discussions,
				{ source: 'Lobsters', url: 'https://lobste.rs/s/x', comments: 2, points: 3 },
			],
		};
		expect(sourceLine(twoSources)).toBe('On Hacker News and Lobsters');
	});

	it('leads with GitHub stars for a repository', () => {
		expect(sourceLine(story(2))).toBe('On GitHub, 1,240 new stars today, and on Hacker News');
		expect(sourceLine(story(4))).toBe('On GitHub, 1 new star today');
	});
});

describe('links', () => {
	it('writes discussion links with counts', () => {
		expect(discussionLinkText(story(1).discussions[0]!)).toBe('184 comments and 612 points on Hacker News');
		expect(discussionLinkText(story(3).discussions[0]!)).toBe('1 comment and 241 points on Hacker News');
		expect(discussionLinkText(story(8).discussions[0]!)).toBe('0 comments and 1 point on Hacker News');
	});

	it('labels the source link by its kind', () => {
		expect(sourceLinkLabel(story(1))).toBe('Read the post');
		expect(sourceLinkLabel(story(2))).toBe('View the repository');
		expect(sourceLinkLabel(story(6))).toBe('Read the postmortem');
		expect(sourceLinkLabel({ ...story(3), grounding: 'article' })).toBe('Read the paper');
	});

	it('hedges the link when the summary came from the comments, and drops it without a URL', () => {
		expect(sourceLinkLabel(story(3))).toBe('Open the original link');
		expect(sourceLinkLabel(story(7))).toBeNull();
	});
});

it('writes the footer from min_relevance', () => {
	expect(footer(fixture)).toBe(
		"The closer a story matches what you follow, the bigger it's set. Stories scoring under 4 were left out.",
	);
});
