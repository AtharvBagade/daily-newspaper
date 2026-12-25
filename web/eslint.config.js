// Enforces the import rules in docs/project-structure.md: code flows one way
// (shared -> features -> app) and features don't import from each other.
import { readdirSync } from 'node:fs';
import babelParser from '@babel/eslint-parser';
import importPlugin from 'eslint-plugin-import';

const SHARED = ['assets', 'components', 'config', 'hooks', 'lib', 'stores', 'testing', 'types', 'utils'];

// One zone per feature folder, so a new feature is covered without editing this file.
const features = readdirSync(new URL('./src/features', import.meta.url), { withFileTypes: true })
	.filter((entry) => entry.isDirectory())
	.map((entry) => entry.name);

export default [
	{ ignores: ['dist/', 'node_modules/'] },
	{
		files: ['src/**/*.{ts,tsx}'],
		languageOptions: {
			// typescript-eslint doesn't support TypeScript 7, so Babel parses the
			// syntax. These rules only need imports, not type information.
			parser: babelParser,
			parserOptions: {
				requireConfigFile: false,
				babelOptions: {
					presets: ['@babel/preset-typescript', '@babel/preset-react'],
				},
			},
		},
		plugins: { import: importPlugin },
		settings: {
			'import/resolver': { node: { extensions: ['.ts', '.tsx', '.js', '.mjs', '.json'] } },
		},
		rules: {
			'import/no-restricted-paths': [
				'error',
				{
					basePath: import.meta.dirname,
					zones: [
						// Features don't import from each other.
						...features.map((feature) => ({
							target: `./src/features/${feature}`,
							from: './src/features',
							except: [`./${feature}`],
							message: 'Features must not import from each other; compose them in src/app.',
						})),

						// Features never import from the app layer.
						{
							target: './src/features',
							from: './src/app',
							message: 'Code flows shared -> features -> app; features must not import from src/app.',
						},

						// Shared folders never import from features or the app layer.
						{
							target: SHARED.map((folder) => `./src/${folder}`),
							from: ['./src/features', './src/app'],
							message: 'Shared code must not import from src/features or src/app.',
						},
					],
				},
			],
		},
	},
];
