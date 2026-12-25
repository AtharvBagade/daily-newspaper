import { Label } from 'umber-react';
import type { Story } from '../../../../types/generated/v1/edition';
import { tier } from './copy';

/** The score and relevance reason beside a tier A or B story. */
export function MarginNote({ story }: { story: Story }) {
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
