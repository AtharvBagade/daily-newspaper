# Design Document

## Overview

This document specifies the reader-facing design of the edition page: layout, typography, colour, components, copy and theming. It is the source of truth for the HTML templates.

The system architecture (pipeline, MCP source contract, storage, LLM passes) will be added to this document once it is settled.

Reference mock-ups: [Design canvas](https://claude.ai/artifact/2A2Z8p5wpzmWfBueyS1BS9), boards **Edition page, Sentient headlines** (light) and **Edition page, Sentient headlines, dark**.

### Design principles

1. **Relevance sets the scale.** How closely a story matches the reader's interests decides how large it is set. There are no relevance bars, badges or meters; the layout itself is the ranking.
2. **Reading comes first.** Body text is set for comfortable reading: at most about 70 characters per line, generous line height, high contrast.
3. **One accent.** Orange is used only for relevance scores and the source-failure notice. Everything else is ink, greys and link blue.
4. **Plain sentences over chrome.** Source, popularity and links are written as short sentences ("184 comments on Hacker News"), not badges, pills or icon rows.

## Theming

The page supports a light and a dark theme. The default is set in configuration:

```yaml
theme:
  default: system   # system | light | dark
```

| Value | Behaviour |
| --- | --- |
| `system` (default) | Follows the reader's operating-system setting via `prefers-color-scheme`. |
| `light` | Always light. |
| `dark` | Always dark. |

Implementation:

- All colours are CSS custom properties on `:root`. The light values are the defaults.
- The renderer writes `data-theme="light"` or `data-theme="dark"` on `<html>` when `theme.default` is `light` or `dark`, and omits it for `system`.
- CSS:

```css
:root { /* light tokens */ }
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) { /* dark tokens */ }
}
:root[data-theme="dark"] { /* dark tokens */ }
```

- No JavaScript and no in-page theme toggle.

## Colour tokens

| Token | Role | Light | Dark |
| --- | --- | --- | --- |
| `--bg` | Page background | `#F3F5F8` | `#10151F` |
| `--ink` | Headlines, date, strong text | `#1B2433` | `#E6EAF2` |
| `--body` | Summaries | `#26304A` | `#C9D1DE` |
| `--note` | Editor line, margin notes | `#3A4458` | `#B9C2D2` |
| `--muted` | Source line, "Posted as", footer | `#56607A` | `#9AA4B8` |
| `--link` | Links | `#2346A8` | `#8FB0FF` |
| `--link-hover` | Link hover | `#16307A` | `#B5CBFF` |
| `--accent` | Large score numerals, failure notice border, focus ring | `#E4572E` | `#F0714A` |
| `--accent-text` | Score text below 24px | `#B83F1A` | `#F0714A` |
| `--warning-text` | Discussion-only note | `#8A3A1C` | `#F2A27E` |
| `--surface` | Tags | `#E3E8F0` | `#1F2838` |
| `--rule` | Dividers | `#D6DCE6` | `#2A3446` |
| `--notice-bg` | Source-failure notice background | `#FFFFFF` | `#1B2332` |

Contrast against `--bg` (WCAG 2.1):

| Pair | Light | Dark | Requirement |
| --- | --- | --- | --- |
| `--ink` | 14.3:1 | 15.2:1 | 4.5:1 |
| `--body` | 12.0:1 | 11.9:1 | 4.5:1 |
| `--note` | 9.0:1 | 10.2:1 | 4.5:1 |
| `--muted` | 5.7:1 | 7.3:1 | 4.5:1 |
| `--link` | 7.7:1 | 8.6:1 | 4.5:1 |
| `--accent` (24px and larger only) | 3.4:1 | 6.2:1 | 3:1 |
| `--accent-text` | 5.1:1 | 6.2:1 | 4.5:1 |
| `--warning-text` | 7.1:1 | 8.9:1 | 4.5:1 |

`--accent` is too light for small text in the light theme. Anything under 24px uses `--accent-text`.

## Typography

| Family | Use | Weights | Source |
| --- | --- | --- | --- |
| Sentient | Date, headlines, score numerals, editor line, margin notes | 500, 700, italic 400, italic 500 | Self-hosted WOFF2 from Fontshare. ITF Free Font License permits self-hosting via `@font-face`. |
| IBM Plex Sans | Summaries, source lines, tags, links, notices, footer | 400, 500, 600 | Google Fonts, or self-hosted |

Fallbacks: `Sentient, Georgia, serif` and `'IBM Plex Sans', system-ui, sans-serif`. All faces use `font-display: swap`.

### Type scale

| Element | Family | Size | Weight | Line height | Tracking |
| --- | --- | --- | --- | --- | --- |
| Date (h1) | Sentient | `clamp(56px, 11vw, 132px)` | 700 | 0.92 | -0.03em |
| Editor line | Sentient italic | 22px | 400 | 1.45 | 0 |
| Lead headline (rank 1) | Sentient | `clamp(32px, 4.4vw, 50px)` | 700 | 1.1 | -0.015em |
| Tier A headline | Sentient | `clamp(28px, 3.6vw, 40px)` | 700 | 1.1 | -0.015em |
| Tier B headline | Sentient | 30px | 700 | 1.1 | -0.015em |
| Tier C headline | Sentient | 22px | 700 | 1.2 | 0 |
| Score numeral, tier A | Sentient italic | 88px | 500 | 0.85 | 0 |
| Score numeral, tier B | Sentient italic | 56px | 500 | 0.85 | 0 |
| Margin note | Sentient italic | 16px | 400 | 1.45 | 0 |
| Summary, tier A | Plex | 18px | 400 | 1.65 | 0 |
| Summary, tiers B and C | Plex | 16px / 15px | 400 | 1.6 | 0 |
| Source line | Plex | 14px (13px in C) | 400 | 1.4 | 0 |
| "Posted as" line | Plex | 13px (12px in C) | 400 | 1.4 | 0 |
| Tags | Plex | 12px | 400 | 1.4 | 0 |
| Links | Plex | 14px | 400 | 1.4 | 0 |

Summaries are capped at `max-width: 680px` to keep lines under about 75 characters.

## Layout

Page container: `max-width: 1040px`, centred, padding `48px 24px 72px`. Vertical gap between header, stories and footer: 64px.

```
┌──────────────────────────────────────────────────────────┐
│ Daily Newspaper                       Yesterday's paper  │
│                                                          │
│ Monday,                                                  │
│ 30 November                          (date, h1)          │
│ Today leans toward LLM internals and Go. …  (editor line)│
├──────────────────────────────────────────────────────────┤
│ [source-failure notice, only when a source failed]       │
├────────────┬─────────────────────────────────────────────┤
│ 9 / 10     │ On Hacker News and Lobsters                 │
│ margin     │ HEADLINE (tier A)                           │
│ note       │ Posted as "…"                               │
│            │ [image, full width]                         │
│            │ Summary …                                   │
│            │ tags · links                                │
├────────────┼─────────────────────────────────────────────┤
│ 8 / 10     │ Headline (tier B)                           │
│ note       │ [image, max 420px]  summary  tags  links    │
├────────────┴─────────────────────────────────────────────┤
│ ┌──────────────────────┐  ┌──────────────────────┐       │
│ │ tier C card          │  │ tier C card          │       │
│ └──────────────────────┘  └──────────────────────┘       │
├──────────────────────────────────────────────────────────┤
│ footer                                                   │
└──────────────────────────────────────────────────────────┘
```

### Relevance tiers

Every story is placed in a tier by its relevance score. Stories keep their rank order: tiers A and B render as one column in rank order, then tier C as a grid in rank order.

| Tier | Score | Layout | Score display | Image |
| --- | --- | --- | --- | --- |
| A | 9–10 | Margin note column + main column | 88px numeral in margin | Full width of main column |
| B | 7–8 | Margin note column + main column | 56px numeral in margin | Up to 420px wide |
| C | min_relevance–6 | Grid card, `repeat(auto-fit, minmax(280px, 1fr))`, gap 40px 48px | Inline: "6 / 10." before the note, `--accent-text` | Full card width, above the source line |

The rank 1 story uses the lead headline size regardless of tier. Stories scoring under the configured minimum relevance are not shown (Requirement 10.5). Every published story scoring below 7 is tier C, so lowering the minimum below 5 widens tier C rather than adding a tier.

### Story row (tiers A and B)

- A flex row with `flex-wrap: wrap` and gap `12px 48px`.
- Margin column: `flex: 0 1 190px`. Main column: `flex: 999 1 460px; min-width: 0`.
- Vertical gap between stories: 72px.
- On narrow screens the margin column wraps above the main column and reads as an intro note.

### Responsive behaviour

- No fixed widths except `max-width` caps. Everything reflows at 360px.
- The date scales with `clamp()` and breaks onto two lines ("Monday," / "30 November").
- Tier C collapses to one column below about 650px.

## Components

### Header

- Top row: paper name (Plex 14px, 600, `--ink`) on the left, "Yesterday's paper" link on the right. The link is omitted on the first edition.
- Date as the page's `h1`, formatted `{Weekday},` newline `{D Month}`.
- Editor line, generated in code (not by the LLM):
  - `Today leans toward {A} and {B}.` where A and B are the interests matched most often by the published stories, counted from each story's matched interests (once per story). Name only A (`Today leans toward {A}.`) when there is no B or B's count is less than half of A's. Ties go to the interest with the higher profile weight, then to the one listed first in the profile. If no story matched an interest, omit this sentence.
  - Followed by: `{N} stories from {M} posts on {sources}, ready at {ready time}.` N is the number of published stories. M is every item collected in the coverage window from the sources that responded, before filtering. Sources are the ones that responded. The ready time is in 12-hour form, e.g. `7:00 am`. Numbers under 10 are written as words.

### Source-failure notice

- Shown only when a source failed (Requirement 12.2). `role="status"`.
- 2px `--accent` border, 10px radius, `--notice-bg` background, Plex 15px.
- Copy: `{Sources} {was|were} unavailable today, so this paper uses {remaining sources} only.` Failed sources are joined with "and" ("GitHub and Lobsters were unavailable today…").
- The notice never explains why a source failed. The kind of failure, the attempts and the reason are logged to stdout.

### Margin note (tiers A and B)

- Score numeral: `{score}` in Sentient italic, `--accent`, followed by ` / 10` at 18px in `--muted`.
- Note: the story card's `relevance_reason`, one sentence, Sentient italic 16px, `--note`.
- Pass 1 must write the reason as a margin note: lead with the matched interest in the reader's own words, then why. Example: "You follow LLM internals, and this walks through KV-cache memory one step at a time."

### Story main column

Order of elements:

1. Source line (`--muted`):
   - Discussion sources: `On Hacker News`, `On Hacker News and Lobsters`.
   - GitHub: `On GitHub, {N} new stars today`.
   - A GitHub repository also posted on a discussion source: `On GitHub, {N} new stars today, and on Hacker News`.
2. Headline: the rewritten title, linked to the source. Link colour is `--ink`, no underline.
3. `Posted as "{original title}"` (Requirement 5.5).
4. Discussion-only note, shown when the story's grounding is `discussion_only` (Requirement 6.3): "The article couldn't be fetched, so this summary comes from the comments." in `--warning-text`, 13px, 500. Grounding is set by the enrich step from what was actually fetched, never by the model, so the note cannot be dropped by a model mistake.
5. Image, when available (Requirement 8): `aspect-ratio: 1200 / 630`, `object-fit: cover`, 10px radius, descriptive `alt` text. No placeholder when absent.
6. Summary.
7. Tags: 12px Plex on `--surface`, 6px radius, padding `3px 9px`, gap 6px.
8. Links row, gap `6px 22px`:
   - Source link: the story card's `source_link_label`, written by the summary pass to fit what the link is (e.g. `Read the post`, `Read the paper`, `Read the postmortem`, `View the repository`). It starts with a verb and is at most 40 characters. When the grounding is `discussion_only` the renderer replaces it with `Open the original link`.
   - One per discussion (GitHub items have none): `{comments} comments and {points} points on {Source}`, e.g. "184 comments and 612 points on Hacker News" (Requirement 9.2). The mock-ups show comments only; points are required.

### Tier C card

- Top border 1px `--rule`, padding-top 20px, vertical gap 10px.
- Same elements as the main column, plus the inline score and note after the summary: "**6 / 10.** Systems programming, two opposite answers to one question."

### Footer

- 1px `--rule` top border, Plex 14px, `--muted`.
- Copy: "The closer a story matches what you follow, the bigger it's set. Stories scoring under {min_relevance} were left out."

## Interaction and accessibility

- Every link has a visible focus ring: `outline: 2px solid var(--accent); outline-offset: 3px`.
- Links are underlined (1px, offset 3px) except headline links, which are identified by size and position.
- Stories are an ordered list (`<ol>`), so screen readers announce rank.
- Images carry descriptive `alt` text from the source when available, otherwise "Preview image for {title}".
- No motion.

## Requirement traceability

| Requirement | Where in this design |
| --- | --- |
| 5.1–5.4 Factual titles | Story headline |
| 5.5 Original title | "Posted as" line |
| 6.3 Discussion-only label | Discussion-only note |
| 7.1 Tags | Tags |
| 8.1–8.3 Images | Image rules; no placeholder when absent |
| 9.1–9.3 Story details | Source line, links row |
| 10.2 Relevance reason | Margin note and tier C note |
| 10.4, 10.8 Ranked list | Relevance tiers, rank order preserved, no section headings |
| 12.2 Source-failure note | Source-failure notice |
| 13.1–13.3 Web delivery | Header navigation |
| 13.4 Editor line | Header |
| 18.1–18.2 Theme | Theming |
