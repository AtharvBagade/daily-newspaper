// Reader-facing sentences for schema version 1 editions.

import { clockTimeOf, count, digits, joinNames, sentenceCase } from '../../../../utils/format';
import type { Discussion, Edition, FailedSource, Story } from '../../../../types/generated/v1/edition';

export type Tier = 'a' | 'b' | 'c';

/** A is 9–10, B is 7–8, and everything published below 7 is C. */
export function tier(relevance: number): Tier {
	if (relevance >= 9) return 'a';
	if (relevance >= 7) return 'b';
	return 'c';
}

export function respondingSources(edition: Edition): string[] {
	const failed = new Set(edition.failed_sources.map((f) => f.name));
	return edition.sources.filter((s) => !failed.has(s));
}

/** "Today leans toward Go and systems and LLM internals. Eight stories from 412 posts on Hacker News and GitHub, ready at 7:00 am." */
export function editorLine(edition: Edition): string {
	const sentences = [];
	if (edition.lean.length > 0) sentences.push(`Today leans toward ${joinNames(edition.lean)}.`);
	const stories = count(edition.stories.length, 'story', 'stories');
	const posts = count(edition.candidate_count, 'post');
	sentences.push(
		sentenceCase(
			`${stories} from ${posts} on ${joinNames(respondingSources(edition))}, ready at ${clockTimeOf(edition.ready_at)}.`,
		),
	);
	return sentences.join(' ');
}

/** "Lobsters didn't respond after three attempts, so today's paper uses Hacker News and GitHub only." */
export function failureNotice(failed: FailedSource, edition: Edition): string {
	const attempts = count(failed.attempts, 'attempt');
	return `${failed.name} didn't respond after ${attempts}, so today's paper uses ${joinNames(respondingSources(edition))} only.`;
}

/** "On Hacker News and Lobsters", "On GitHub, 1,240 new stars today", or both joined. */
export function sourceLine(story: Story): string {
	const discussed = [...new Set(story.discussions.map((d) => d.source))];
	if (story.stars_gained === null) return `On ${joinNames(discussed)}`;
	const stars = `On GitHub, ${count(story.stars_gained, 'new star', 'new stars', digits)} today`;
	return discussed.length > 0 ? `${stars}, and on ${joinNames(discussed)}` : stars;
}

/** "184 comments and 612 points on Hacker News". */
export function discussionLinkText(discussion: Discussion): string {
	const comments = count(discussion.comments, 'comment', 'comments', digits);
	const points = count(discussion.points, 'point', 'points', digits);
	return `${comments} and ${points} on ${discussion.source}`;
}

const SOURCE_LINK_LABELS: Record<Story['link_kind'], string | null> = {
	post: 'Read the post',
	paper: 'Read the paper',
	postmortem: 'Read the postmortem',
	repository: 'View the repository',
	discussion: null,
};

/** The source link's label, or null when the story has no link of its own. */
export function sourceLinkLabel(story: Story): string | null {
	if (story.url === null) return null;
	if (story.grounding === 'discussion_only') return 'Open the original link';
	return SOURCE_LINK_LABELS[story.link_kind];
}

export function footer(edition: Edition): string {
	return (
		"The closer a story matches what you follow, the bigger it's set. " +
		`Stories scoring under ${edition.min_relevance} were left out.`
	);
}
