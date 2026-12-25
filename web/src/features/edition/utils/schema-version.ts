// Which schema versions the reader can render. Old versions stay supported
// after a redesign so earlier editions remain readable (Requirement 13.5).

export const LATEST_VERSION = 1;

/** The file was written by a newer pipeline than this reader understands. */
export class NewerVersionError extends Error {}

/** Returns `data` typed as T when its schema_version is supported, or throws. */
export function checkVersion<T>(data: unknown): T {
	const version = (data as { schema_version?: unknown } | null)?.schema_version;
	if (typeof version !== 'number' || !Number.isInteger(version)) throw new Error('No schema_version');
	if (version > LATEST_VERSION) throw new NewerVersionError();
	if (version < 1) throw new Error(`Unsupported schema_version ${version}`);
	return data as T;
}
