// Downloads Sentient from Fontshare into src/assets/fonts/. Its licence (ITF Free
// Font License) allows self-hosting but not redistributing the files, so they
// are not committed: each install fetches its own copy. Skips the download
// when the files are already present.
import { access, mkdir, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const FONTS = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../src/assets/fonts');
const CSS_API = 'https://api.fontshare.com/v2/css?f[]=sentient@500,700,401&display=swap';
const LICENSE_URL = 'https://www.fontshare.com/licenses/itf-ffl';

// Fontshare's weight and style for each file the stylesheet references.
const FILES = {
	'Sentient-Medium.woff2': { weight: '500', style: 'normal' },
	'Sentient-Bold.woff2': { weight: '700', style: 'normal' },
	'Sentient-Italic.woff2': { weight: '400', style: 'italic' },
};

const exists = (file) =>
	access(path.join(FONTS, file)).then(
		() => true,
		() => false,
	);

async function main() {
	const missing = [];
	for (const file of Object.keys(FILES)) if (!(await exists(file))) missing.push(file);
	if (missing.length === 0) return;

	console.log(`Downloading Sentient from Fontshare (${missing.join(', ')})`);
	const css = await (await fetchOk(CSS_API)).text();
	const faces = [...css.matchAll(/@font-face\s*{([^}]*)}/g)].map(([, body]) => ({
		weight: body.match(/font-weight:\s*(\d+)/)?.[1],
		style: body.match(/font-style:\s*(\w+)/)?.[1],
		url: body.match(/url\('([^']+\.woff2)'\)/)?.[1],
	}));

	await mkdir(FONTS, { recursive: true });
	for (const file of missing) {
		const { weight, style } = FILES[file];
		const face = faces.find((f) => f.weight === weight && f.style === style && f.url);
		if (!face) throw new Error(`Fontshare's stylesheet has no Sentient ${weight} ${style}`);
		const url = face.url.startsWith('//') ? `https:${face.url}` : face.url;
		const bytes = Buffer.from(await (await fetchOk(url)).arrayBuffer());
		await writeFile(path.join(FONTS, file), bytes);
	}
	await writeFile(
		path.join(FONTS, 'LICENSE-Sentient.txt'),
		`Sentient by Indian Type Foundry, downloaded from Fontshare.\nLicensed under the ITF Free Font License: ${LICENSE_URL}\n`,
	);
}

async function fetchOk(url) {
	const response = await fetch(url);
	if (!response.ok) throw new Error(`${url} answered ${response.status}`);
	return response;
}

main().catch((error) => {
	console.error(`Could not download Sentient: ${error.message}`);
	console.error('Download it from https://www.fontshare.com/fonts/sentient and put');
	console.error(`${Object.keys(FILES).join(', ')} in ${FONTS}.`);
	process.exit(1);
});
