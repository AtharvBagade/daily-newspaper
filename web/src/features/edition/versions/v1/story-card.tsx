import {
	Badge,
	Card,
	CardContent,
	CardDescription,
	CardFooter,
	CardHeader,
	CardMeta,
	CardTitle,
	Label,
} from 'umber-react';
import type { Interest, Story } from '../../../../types/generated/v1/edition';
import { discussionLinkText, sourceLine, sourceLinkLabel, tier, type Tier } from './copy';

export function StoryCard({ story, color }: { story: Story; color: Interest['color'] | undefined }) {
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
