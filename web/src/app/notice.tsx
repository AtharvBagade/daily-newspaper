import { Card, CardContent } from 'umber-react';
import './notice.css';

/** A page that shows a message instead of an edition. */
export function Notice({ title, children }: { title: string; children?: React.ReactNode }) {
	return (
		<Card variant="flat" className="notice">
			<CardContent>
				<h1 className="notice-title">{title}</h1>
				{children ? <p className="notice-body">{children}</p> : null}
			</CardContent>
		</Card>
	);
}
