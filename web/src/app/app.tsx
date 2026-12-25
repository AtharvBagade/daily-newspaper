import { useEffect, useState } from 'react';
import { TopBar } from 'umber-react';
import { editionPath, editionTitle, SITE_NAME } from '../utils/format';
import { resolveRoute, type Route } from './router';
import { EditionRoute } from './routes/edition';
import { LoadFailedRoute } from './routes/load-failed';
import { MissingDateRoute } from './routes/missing-date';
import { NewerVersionRoute } from './routes/newer-version';
import { NoEditionsRoute } from './routes/no-editions';

export function App({ pathname = window.location.pathname }: { pathname?: string }) {
	const [route, setRoute] = useState<Route | null>(null);

	useEffect(() => {
		let current = true;
		resolveRoute(pathname).then((resolved) => {
			if (current) setRoute(resolved);
		});
		return () => {
			current = false;
		};
	}, [pathname]);

	useEffect(() => {
		document.title = route?.kind === 'edition' ? editionTitle(route.edition.date) : SITE_NAME;
	}, [route]);

	const previous = route?.kind === 'edition' ? route.previous : null;

	return (
		<>
			<TopBar
				back={previous ? { href: editionPath(previous), label: "Yesterday's paper" } : undefined}
				breadcrumb={SITE_NAME}
			/>
			<main className="page" aria-busy={route === null}>
				{route ? <RouteContent route={route} /> : null}
			</main>
		</>
	);
}

function RouteContent({ route }: { route: Route }) {
	switch (route.kind) {
		case 'edition':
			return <EditionRoute edition={route.edition} />;
		case 'missing-date':
			return <MissingDateRoute date={route.date} />;
		case 'no-editions':
			return <NoEditionsRoute readyTime={route.readyTime} />;
		case 'newer-version':
			return <NewerVersionRoute />;
		case 'load-failed':
			return <LoadFailedRoute />;
	}
}
