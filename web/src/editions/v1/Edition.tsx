import {
	Badge,
	Card,
	CardContent,
	CardDescription,
	CardFooter,
	CardHeader,
	CardMeta,
	CardTitle,
	Hero,
	Label,
} from 'umber-react';
import { dateHeading } from '../../copy';
import type { Edition as EditionData, Interest, Story as StoryData } from '../../types/v1/edition';
import {
	discussionLinkText,
	editorLine,
	failureNotice,
	footer,
	sourceLine,
	sourceLinkLabel,
	tier,
	type Tier,
} from './copy';

type Pastel = Interest['color'];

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
							<Story story={story} color={colors.get(story.matched_interest)} />
						</li>
					))}
				</ol>
			) : null}

			{small.length > 0 ? (
				<ol className="stories-c" start={large.length + 1}>
					{small.map((story) => (
						<li key={story.rank}>
							<Story story={story} color={colors.get(story.matched_interest)} />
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

function MarginNote({ story }: { story: StoryData }) {
	return (
		<div className="margin-note">
			<p className={`score score--${tier(story.relevance)}`}>
				<span className="score-numeral">{story.relevance}</span>
				<Label> / 10</Label>
			</p>
			<p className="margin-reason">{story.relevance_reason}</p>
		</div>
	);
}

function Story({ story, color }: { story: StoryData; color: Pastel | undefined }) {
	const storyTier: Tier = tier(story.relevance);
	const titleHref = story.url ?? story.discussions[0]?.url;
	const linkLabel = sourceLinkLabel(story);
	const classes = ['story', `story--${storyTier}`];
	if (story.rank === 1) classes.push('story--lead');

	return (
		<Card as="article" data-cat={color} className={classes.join(' ')}>
			<CardMeta>
				<Label>{sourceLine(story)}</Label>
				<Badge tone="pastel" color={color}>
					{story.matched_interest}
				</Badge>
			</CardMeta>

			{story.image ? (
				<img
					className="story-image"
					src={story.image.url}
					alt={story.image.alt}
					width={1200}
					height={630}
					loading={story.rank === 1 ? 'eager' : 'lazy'}
					decoding="async"
				/>
			) : null}

			<CardHeader>
				<CardTitle as={storyTier === 'c' ? 'h3' : 'h2'} className="story-title">
					{titleHref ? <a href={titleHref}>{story.title}</a> : story.title}
				</CardTitle>
				<CardDescription>Posted as “{story.original_title}”</CardDescription>
			</CardHeader>

			<CardContent>
				{storyTier === 'c' ? (
					<p className="inline-score">
						<strong>{story.relevance} / 10.</strong> <em>{story.relevance_reason}</em>
					</p>
				) : null}
				{story.grounding === 'discussion_only' ? (
					<p className="grounding">
						<Badge tone="status" status="warning">
							Summarized from the comments
						</Badge>
					</p>
				) : null}
				<p className="summary">{story.summary}</p>
				<ul className="tags" aria-label="Tags">
					{story.tags.map((tag) => (
						<li key={tag}>
							<Badge tone="status" className="tag">
								{tag}
							</Badge>
						</li>
					))}
				</ul>
			</CardContent>

			<CardFooter className="story-links">
				{linkLabel && story.url ? <a href={story.url}>{linkLabel}</a> : null}
				{story.discussions.map((discussion) => (
					<a key={discussion.url} href={discussion.url}>
						{discussionLinkText(discussion)}
					</a>
				))}
			</CardFooter>
		</Card>
	);
}
