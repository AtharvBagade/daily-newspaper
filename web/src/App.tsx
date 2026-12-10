import { useEffect, useState } from 'react';
import { Card, CardContent, TopBar } from 'umber-react';
import { clockTime, dayMonth, editionPath, editionTitle, SITE_NAME } from './copy';
import { renderEdition } from './editions';
import { loadPage, type Page } from './load';

export function App({ pathname = window.location.pathname }: { pathname?: string }) {
	const [page, setPage] = useState<Page | null>(null);

	useEffect(() => {
		let current = true;
		loadPage(pathname).then((loaded) => {
			if (current) setPage(loaded);
		});
		return () => {
			current = false;
		};
	}, [pathname]);

	useEffect(() => {
		document.title = page?.kind === 'edition' ? editionTitle(page.edition.date) : SITE_NAME;
	}, [page]);

	const previous = page?.kind === 'edition' ? page.previous : null;

	return (
		<>
			<TopBar
				back={previous ? { href: editionPath(previous), label: "Yesterday's paper" } : undefined}
				breadcrumb={SITE_NAME}
			/>
			<main className="page" aria-busy={page === null}>
				{page ? <PageContent page={page} /> : null}
			</main>
		</>
	);
}

function PageContent({ page }: { page: Page }) {
	switch (page.kind) {
		case 'edition':
			return renderEdition(page.edition);
		case 'missing':
			return (
				<Notice title={`There's no paper for ${dayMonth(page.date)}.`}>
					<a href="/">Read the latest paper</a>
				</Notice>
			);
		case 'no-editions':
			return <Notice title="No editions yet.">The first one will be ready at {clockTime(page.readyTime)}.</Notice>;
		case 'newer-version':
			return <Notice title="This edition needs a newer version of the reader." />;
		case 'failed':
			return (
				<Notice title="The paper couldn't be loaded.">
					Check that the newspaper service is running, then reload.
				</Notice>
			);
	}
}

function Notice({ title, children }: { title: string; children?: React.ReactNode }) {
	return (
		<Card variant="flat" className="notice">
			<CardContent>
				<h1 className="notice-title">{title}</h1>
				{children ? <p className="notice-body">{children}</p> : null}
			</CardContent>
		</Card>
	);
}
