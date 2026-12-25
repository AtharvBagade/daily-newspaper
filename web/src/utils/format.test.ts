import { describe, expect, it } from 'vitest';
import {
	clockTime,
	clockTimeOf,
	count,
	dateHeading,
	dayMonth,
	digits,
	editionTitle,
	isIsoDate,
	joinNames,
	numberInWords,
} from './format';

describe('numbers', () => {
	it.each([
		[0, 'zero'],
		[7, 'seven'],
		[9, 'nine'],
		[10, '10'],
		[412, '412'],
		[1240, '1,240'],
	])('writes %i as %s', (n, text) => expect(numberInWords(n)).toBe(text));

	it('counts in words, with digits on request', () => {
		expect(count(1, 'story', 'stories')).toBe('one story');
		expect(count(8, 'story', 'stories')).toBe('eight stories');
		expect(count(412, 'post')).toBe('412 posts');
		expect(count(1, 'comment', 'comments', digits)).toBe('1 comment');
		expect(count(0, 'comment', 'comments', digits)).toBe('0 comments');
	});
});

describe('joinNames', () => {
	it.each([
		[['Hacker News'], 'Hacker News'],
		[['Hacker News', 'GitHub'], 'Hacker News and GitHub'],
		[['Hacker News', 'GitHub', 'Lobsters'], 'Hacker News, GitHub, and Lobsters'],
	])('joins %j', (names, text) => expect(joinNames(names)).toBe(text));
});

describe('dates and times', () => {
	it('writes the date heading, title and day', () => {
		expect(dateHeading('2026-11-30')).toEqual(['Monday,', '30 November']);
		expect(dayMonth('2026-11-01')).toBe('1 November');
		expect(editionTitle('2026-11-30')).toBe('Monday, 30 November · Daily Newspaper');
	});

	it.each([
		['07:00', '7:00 am'],
		['00:05', '12:05 am'],
		['12:30', '12:30 pm'],
		['18:45', '6:45 pm'],
	])('writes %s as %s', (hhmm, text) => expect(clockTime(hhmm)).toBe(text));

	it("reads a timestamp's own wall-clock time, not the browser's", () => {
		expect(clockTimeOf('2026-11-30T07:00:00+05:30')).toBe('7:00 am');
		expect(clockTimeOf('2026-11-30T19:15:00-08:00')).toBe('7:15 pm');
	});

	it('accepts only real dates', () => {
		expect(isIsoDate('2026-11-30')).toBe(true);
		expect(isIsoDate('2028-02-29')).toBe(true);
		expect(isIsoDate('2026-02-29')).toBe(false);
		expect(isIsoDate('2026-13-01')).toBe(false);
		expect(isIsoDate('2026-1-01')).toBe(false);
	});
});
