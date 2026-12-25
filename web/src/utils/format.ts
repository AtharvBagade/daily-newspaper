// Wording shared by every edition version: numbers, lists and dates.

const NUMBER_WORDS = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine'];

export const SITE_NAME = 'Daily Newspaper';

/** Numbers under 10 as words, larger ones as digits: "seven", "412", "1,240". */
export function numberInWords(n: number): string {
	return NUMBER_WORDS[n] ?? digits(n);
}

/** Digits with thousands separators: "1,240". */
export function digits(n: number): string {
	return n.toLocaleString('en-GB');
}

/** "one story", "eight stories"; pass `digits` to keep numerals: "1 comment". */
export function count(
	n: number,
	singular: string,
	plural = `${singular}s`,
	format: (n: number) => string = numberInWords,
): string {
	return `${format(n)} ${n === 1 ? singular : plural}`;
}

/** "A", "A and B", "A, B, and C". */
export function joinNames(names: string[]): string {
	if (names.length <= 2) return names.join(' and ');
	return `${names.slice(0, -1).join(', ')}, and ${names.at(-1)}`;
}

export function sentenceCase(text: string): string {
	return text.charAt(0).toUpperCase() + text.slice(1);
}

function dateParts(isoDate: string): { weekday: string; dayMonth: string } {
	const [year, month, day] = isoDate.split('-').map(Number) as [number, number, number];
	const date = new Date(Date.UTC(year, month - 1, day));
	const format = (options: Intl.DateTimeFormatOptions) =>
		new Intl.DateTimeFormat('en-GB', { timeZone: 'UTC', ...options }).format(date);
	return { weekday: format({ weekday: 'long' }), dayMonth: format({ day: 'numeric', month: 'long' }) };
}

/** The date heading's two lines: ["Monday,", "30 November"]. */
export function dateHeading(isoDate: string): [string, string] {
	const { weekday, dayMonth } = dateParts(isoDate);
	return [`${weekday},`, dayMonth];
}

/** "30 November". */
export function dayMonth(isoDate: string): string {
	return dateParts(isoDate).dayMonth;
}

/** "Monday, 30 November · Daily Newspaper". */
export function editionTitle(isoDate: string): string {
	const { weekday, dayMonth } = dateParts(isoDate);
	return `${weekday}, ${dayMonth} · ${SITE_NAME}`;
}

/** "07:00" → "7:00 am", "12:30" → "12:30 pm". */
export function clockTime(hhmm: string): string {
	const [hours, minutes] = hhmm.split(':').map(Number) as [number, number];
	const hour = hours % 12 || 12;
	return `${hour}:${String(minutes).padStart(2, '0')} ${hours < 12 ? 'am' : 'pm'}`;
}

/** The wall-clock time of an ISO timestamp in its own offset: "…T07:00:00+05:30" → "7:00 am". */
export function clockTimeOf(isoDateTime: string): string {
	const match = isoDateTime.match(/T(\d{2}:\d{2})/);
	if (!match?.[1]) throw new Error(`Not an ISO date-time: ${isoDateTime}`);
	return clockTime(match[1]);
}

/** A real calendar date in YYYY-MM-DD form. */
export function isIsoDate(text: string): boolean {
	if (!/^\d{4}-\d{2}-\d{2}$/.test(text)) return false;
	const date = new Date(`${text}T00:00:00Z`);
	return !Number.isNaN(date.getTime()) && date.toISOString().startsWith(text);
}

export function editionPath(isoDate: string): string {
	return `/${isoDate}/`;
}
