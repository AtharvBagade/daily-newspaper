import { Badge, Card, CardContent, Hero, Label } from 'umber-react';
import type { Edition as EditionData } from '../../../../types/generated/v1/edition';
import { dateHeading } from '../../../../utils/format';
import { editorLine, failureNotice, footer, tier } from './copy';
import { MarginNote } from './margin-note';
import { StoryCard } from './story-card';
import './edition.css';

export function Edition({ edition }: { edition: EditionData }) {
	const colors = new Map(edition.interests.map((i) => [i.name, i.color]));
	const matched = new Set(edition.stories.map((s) => s.matched_interest));
	const todaysInterests = edition.interests.filter((i) => matched.has(i.name));
	const large = edition.stories.filter((s) => tier(s.relevance) !== 'c');
	const small = edition.stories.filter((s) => tier(s.relevance) === 'c');
	const [weekday, dayMonth] = dateHeading(edition.date);

	return (
		<>
			<Hero
				className="edition-hero"
				title={
					<>
						<span className="date-line">{weekday}</span> <span className="date-line">{dayMonth}</span>
					</>
				}
				lead={editorLine(edition)}
			>
				{todaysInterests.length > 0
					? todaysInterests.map((i) => (
							<Badge key={i.name} tone="pastel" color={i.color}>
								{i.name}
							</Badge>
						))
					: undefined}
			</Hero>

			{edition.failed_sources.length > 0 ? (
				<Card variant="flat" className="source-failure">
					<CardContent>
						<div role="status">
							<Badge tone="status" status="warning">
								Source unavailable
							</Badge>
							{edition.failed_sources.map((failed) => (
								<p key={failed.name}>{failureNotice(failed, edition)}</p>
							))}
						</div>
					</CardContent>
				</Card>
			) : null}

			{large.length > 0 ? (
				<ol className="stories">
					{large.map((story) => (
						<li key={story.rank} className="story-row">
							<MarginNote story={story} />
							<StoryCard story={story} color={colors.get(story.matched_interest)} />
						</li>
					))}
				</ol>
			) : null}

			{small.length > 0 ? (
				<ol className="stories-c" start={large.length + 1}>
					{small.map((story) => (
						<li key={story.rank}>
							<StoryCard story={story} color={colors.get(story.matched_interest)} />
						</li>
					))}
				</ol>
			) : null}

			<footer className="edition-footer">
				<Label as="p">{footer(edition)}</Label>
			</footer>
		</>
	);
}
