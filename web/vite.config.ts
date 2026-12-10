import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

export default defineConfig(({ command }) => ({
	plugins: [react()],
	// public/ holds fixture editions and theme.js for `npm run dev` only. In
	// production the pipeline writes those files next to the built app.
	publicDir: command === 'serve' ? 'public' : false,
	test: {
		environment: 'jsdom',
		setupFiles: ['./src/test/setup.ts'],
		// umber's components import their own CSS, which Node cannot load.
		server: { deps: { inline: ['umber-react'] } },
	},
}));
