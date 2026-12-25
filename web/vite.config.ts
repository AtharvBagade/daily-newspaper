import { existsSync } from 'node:fs';
import path from 'node:path';
import react from '@vitejs/plugin-react';
import { defineConfig, type Plugin } from 'vitest/config';

/**
 * Vite's dev server answers unknown paths with index.html, so a missing
 * edition would come back as 200 and fail to parse. Answer 404 instead, as
 * Caddy does in production, so the "no paper for this date" page shows.
 */
function missingJsonIs404(): Plugin {
	return {
		name: 'missing-json-is-404',
		configureServer(server) {
			const publicDir = path.resolve(server.config.root, 'public');
			server.middlewares.use((req, res, next) => {
				const pathname = (req.url ?? '').split('?')[0]!;
				if (pathname.endsWith('.json') && !existsSync(path.join(publicDir, pathname))) {
					res.statusCode = 404;
					res.end();
					return;
				}
				next();
			});
		},
	};
}

export default defineConfig(({ command }) => ({
	plugins: [react(), missingJsonIs404()],
	// public/ holds fixture editions and theme.js for `npm run dev` only. In
	// production the pipeline writes those files next to the built app.
	publicDir: command === 'serve' ? 'public' : false,
	test: {
		environment: 'jsdom',
		setupFiles: ['./src/testing/setup.ts'],
		// umber's components import their own CSS, which Node cannot load.
		server: { deps: { inline: ['umber-react'] } },
	},
}));
