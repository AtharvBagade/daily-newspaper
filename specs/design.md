# Design Document

## Overview

This document specifies how editions are delivered and how they look: the JSON the pipeline writes, the reader app that renders it, and the reader-facing design built on umber.

It also specifies the configuration file, the command-line interface and the storage layer. The rest of the pipeline (sources, LLM passes) will be added once it is settled.

## Testing standard

Every function is written so it can be verified by both unit tests and end-to-end tests:

- **Pure core.** Logic lives in functions whose parameters are their real inputs (for example `edition_date(now, schedule)`). Unit tests call them directly with exact edge cases.
- **Real entry points.** `load_config`, the CLI and `Storage` read `os.environ`, `datetime.now(tz)` and real files exactly as in production. End-to-end tests run them for real, changing the world around them with pytest's `monkeypatch`, `tmp_path` and real config files.
- **No test-only parameters.** No function takes an argument that only tests override, such as an injected environment or clock.

## Edition output and reader app

The pipeline's output is data, not pages. Each edition is written as a JSON file, and a static React app built with [umber](https://github.com/AtharvBagade/umber) (`umber-react`) renders it in the browser. The Python side never produces HTML.

### Files the pipeline writes

All under `/data/site`:

| Path | Written | Contents |
| --- | --- | --- |
| `editions/<YYYY-MM-DD>.json` | Once per published edition | The edition (schema below) |
| `editions.json` | After every publish | Every published edition, newest first |
| `theme.js` | At startup and after every publish | `window.NEWSPAPER_THEME = "system";` (or `"light"` / `"dark"`) from `theme.default` |
| App files (`index.html`, `assets/…`) | At startup, from the built app in the image | The reader app. Startup replaces app files only, never editions |

Every file is written atomically: write to a temporary file in the same folder, then rename it over the target, so the app never reads a half-written file.

### Edition JSON

```json
{
  "schema_version": 1,
  "date": "2026-11-30",
  "ready_at": "2026-11-30T07:00:00+05:30",
  "generated_at": "2026-11-30T06:41:12+05:30",
  "candidate_count": 412,
  "sources": ["Hacker News", "GitHub", "Lobsters"],
  "failed_sources": [{ "name": "Lobsters", "attempts": 3 }],
  "interests": [
    { "name": "LLM internals", "color": "lavender" },
    { "name": "Go and systems", "color": "mint" }
  ],
  "lean": ["LLM internals", "Go and systems"],
  "min_relevance": 5,
  "stories": [
    {
      "rank": 1,
      "relevance": 9,
      "relevance_reason": "You follow LLM internals, and this walks through KV-cache memory one step at a time.",
      "matched_interest": "LLM internals",
      "title": "Inference engineer rebuilds a paged KV cache in 300 lines of Python…",
      "original_title": "You don't understand KV caches (yet)",
      "summary": "…",
      "grounding": "article",
      "tags": ["llm-inference", "kv-cache"],
      "url": "https://…",
      "link_kind": "post",
      "image": { "url": "https://…/og.png", "alt": "Preview image for …" },
      "stars_gained": null,
      "discussions": [
        { "source": "Hacker News", "url": "https://news.ycombinator.com/item?id=…", "comments": 184, "points": 612 },
        { "source": "Lobsters", "url": "https://lobste.rs/s/…", "comments": 21, "points": 48 }
      ]
    }
  ]
}
```

- `lean`: the one or two interests the published stories match most often, computed by code at publish. The app turns it into the header's editor line.
- `interests`: the configured interests and their umber pastel names, so the app can colour badges without reading the config.
- `link_kind`: `post`, `paper`, `postmortem`, `repository` or `discussion`. It picks the source link's label ("Read the post", "View the repository" and so on).
- `image`: `null` when the source has none.
- `stars_gained`: set only for GitHub stories.

### `editions.json`

```json
{
  "schema_version": 1,
  "ready_time": "07:00",
  "editions": [
    { "date": "2026-11-30", "story_count": 7 },
    { "date": "2026-11-28", "story_count": 5 }
  ]
}
```

`ready_time` is the configured ready time as `HH:MM`, so the app can say when the first edition will arrive before any exists. The first entry is the latest edition. The entry after an edition is its "Yesterday's paper" link, so a missing day (a failed run) is skipped rather than linked to.

### Schema versioning

- The Python models are the source of truth. They are exported as JSON Schema into `schema/`, and the app's TypeScript types are generated from those files, so the two sides cannot drift.
- Adding an optional field keeps the version. Removing, renaming or changing the meaning of a field bumps `schema_version`.
- The app keeps rendering every version it has ever supported, so old editions stay readable after a redesign. An edition with a newer version than the app knows shows: "This edition needs a newer version of the reader."

### Reader app

- Vite, React and TypeScript in `web/`, using `umber-react` components. Built once into static files.
- Routes:
  - `/` shows the latest edition.
  - `/YYYY-MM-DD/` shows that date's edition.
  - A date with no edition shows "There's no paper for {D Month}." with a link to the latest one.
- On load, the app fetches `editions.json` and the edition JSON in parallel. For `/` it fetches `editions.json` first, then the latest edition.
- Moving between editions uses normal links and full page loads, never in-app navigation. The browser then updates the title and focus by itself, which keeps screen readers informed.
- States:
  - **Loading:** `aria-busy="true"` on the main region, with the page frame drawn.
  - **Fetch failure:** "The paper couldn't be loaded. Check that the newspaper service is running, then reload."
  - **No editions yet:** "No editions yet. The first one will be ready at {ready time}."
- The page title is `{Weekday}, {D Month} · Daily Newspaper`.

### Serving

Caddy serves `/data/site` as static files, with one rule that sends dated paths to the app:

```
:8080 {
	root * /data/site
	@edition path_regexp ^/\d{4}-\d{2}-\d{2}/?$
	rewrite @edition /index.html
	file_server
}
```

The `Caddyfile` lives in the repo. Any other path is a normal file or a real 404.

## Configuration

One YAML file holds every setting (Requirement 14.1). It is read with `yaml.safe_load` into pydantic models that forbid unknown keys, so a typo fails at startup instead of being ignored.

```yaml
schedule:
  ready_time: "07:00"        # required, HH:MM
  timezone: Asia/Kolkata     # required, IANA name
  lead_minutes: 20           # default 20, >= 1
  settle_hours: 24           # default 24, >= 0

ranking:
  min_relevance: 5           # default 5, 0–10
  max_stories: 30            # default 30, >= 1

interests:                   # required, at least 1, no upper limit
  - name: LLM internals      # required, unique ignoring case
    description: Inference engines, KV caches, quantization. Not prompt engineering.   # optional
    color: lavender          # optional umber pastel; may repeat
exclusions: []               # list of strings

sources:                     # map of id to source; at least one enabled
  hacker_news:               # snake_case id, the key used in storage
    name: Hacker News        # display name, unique
    command: [newspaper-source-hn]   # argv that starts the source's MCP server
    enabled: true            # default true
    min_popularity: 50       # default 0, >= 0
    env: []                  # names of environment variables passed to this server

models:                      # both required
  summary:
    base_url: http://localhost:11434/v1
    model: qwen3:14b         # required
    api_key_env: null        # name of the env var holding the key; null for local runtimes
    timeout_seconds: 120     # default 120
  editor:
    base_url: https://api.openai.com/v1
    model: gpt-5.1
    api_key_env: OPENAI_API_KEY

retries:
  source_attempts: 3         # total tries including the first, >= 1
  model_attempts: 3          # total tries including the first, >= 1
  run_retries: 2             # extra runs after a failed one, >= 0
  run_delay_minutes: 5       # default 5

theme:
  default: system            # system | light | dark
```

- **Secrets** come only from the environment (Requirement 14.2). A model names the variable holding its key in `api_key_env`; there is no field for the key itself. If `api_key_env` is set and that variable is empty or unset, the service refuses to start. The key is read when the model client is built and is never stored on the config or printed. Variables in a source's `env` are not checked at startup, because each server decides what it needs.
- **Sources** are launched from their `command` (Requirement 16.1), so adding one needs no code change. Each server receives only the environment variables named in its `env`.
- **Interest colours** are resolved at load time: an interest without a `color` gets the least-used pastel so far (see Colour).
- **Errors** (Requirement 14.3): every problem in the file is reported at once, one line each, with the setting's dotted path, for example `config.yaml: schedule.timezone: unknown timezone 'Asia/Kolkatta'`.
- `config.example.yaml` at the repo root shows every setting with a comment.

## Command-line interface

`newspaper` has two global options:

| Option | Fallbacks |
| --- | --- |
| `--config PATH` | `$NEWSPAPER_CONFIG`, then `config.yaml` |
| `--data-dir PATH` | `$NEWSPAPER_DATA_DIR`, then `data/`; holds `newspaper.db` and `site/`. The Docker image sets `/data` |

Commands:

- `newspaper check-config` validates the configuration and prints it with defaults and assigned colours filled in, never secrets.
- `newspaper run [--date YYYY-MM-DD] [--reuse]` generates the edition for one date (Requirements 1.6, 1.7).
  - `--date` defaults to `edition_date(now, schedule)`: the date of the next ready time in the configured timezone.
  - A run started by an operator is **fresh**: it first clears that date's stored items, summaries and publication marks. `--reuse` keeps completed work instead. Automatic retries from the scheduler always reuse it (Requirement 17.5).
  - The existing `editions/<date>.json` is replaced only when the new run publishes, so a failed re-run leaves the old edition in place.

Exit codes: 0 success, 1 run failed, 2 invalid configuration or arguments.

## Storage

SQLite at `<data dir>/newspaper.db`, using the standard library's `sqlite3` with plain SQL. Opening the database turns on foreign keys and WAL mode, and checks `PRAGMA user_version`: 0 means a new file, so the tables are created and the version set to 1; 1 carries on; anything higher refuses to start, because the file was written by a newer version.

A **story is one row per canonical link across all dates**, not per edition. If a post scores below the cut on 30 November and the same link takes off on Lobsters on 1 December, both days see the same story. This makes the no-repeats rule (Requirement 11.1) a single check on `published_in`. Each day writes its own summary from that day's discussions, so summaries are stored per story per date.

| Table | Key | Holds |
| --- | --- | --- |
| `stories` | `key` unique: the canonical URL, or `<source id>:<item id>` for an item with no link | `url`, `published_in` (an edition date or null) |
| `items` | `(source_id, source_item_id)` unique | `date` (the edition whose window first fetched it), `story_id`, title, links, points, comments, `created_at`, `fetched_at` |
| `summaries` | `(story_id, date)` | the summary pass's output as JSON, and `grounding` |
| `editions` | `date` | `status` (`running`, `published` or `failed`), `attempt`, start, finish and publish times, and JSON notes: sources fetched, sources failed, stories skipped |

- Items are always written by upsert: a new fetch refreshes title, points, comments and `fetched_at`, and keeps `date`, `created_at` and `story_id`.
- An `editions` row describes the latest run for that date, not whether an edition file exists.
- Fetched sources are recorded in the notes rather than inferred from stored items, so a retry doesn't re-fetch a source that legitimately returned nothing.
- Clearing a date for a fresh run deletes that date's summaries, publication marks and items, then any story left with no items that was never published. Stories published on earlier dates are never touched.
- When checking for repeats, stories published in the edition being re-run don't count as earlier.
- Timestamps are UTC ISO 8601; edition dates are `YYYY-MM-DD`.

## UI design

Reference mock-ups: [Design canvas](https://claude.ai/artifact/2A2Z8p5wpzmWfBueyS1BS9), boards **Edition page, umber** (light) and **Edition page, umber, dark**.

The page is built from [umber](https://github.com/AtharvBagade/umber) components and follows umber's DESIGN.md: warm paper surfaces, ink text, brown accents, pastels only for categories, sentence case, italics only in running text. Where this document and umber's DESIGN.md disagree on a component's look, umber wins.

### Design principles

1. **Relevance sets the scale.** How closely a story matches the reader's interests decides how large it is set. The layout itself is the ranking.
2. **Reading comes first.** Summaries stay under about 75 characters per line, with generous line height.
3. **Each interest has one colour.** A configured interest gets one umber pastel, used for its badge on every story and in the header key. Pastels are never used for text or large fills.
4. **Plain sentences over chrome.** Sources, popularity and links are written as short sentences ("184 comments and 612 points on Hacker News").

### Theming

```yaml
theme:
  default: system   # system | light | dark
```

| Value | Behaviour |
| --- | --- |
| `system` (default) | Follows the reader's operating-system setting via `prefers-color-scheme`, and changes with it. |
| `light` | Always light. |
| `dark` | Always dark. |

- Dark mode is umber's `dark` class on `<html>`. All colours come from umber's tokens; the app defines none of its own.
- `index.html` loads `/theme.js` synchronously in `<head>`, then a short inline script sets or removes the `dark` class before first paint, so there is no flash of the wrong theme.

### Colour

umber's tokens are used as-is. The ones this page relies on:

| Use | Token |
| --- | --- |
| Page background | `--paper` |
| Cards, top bar | `--surface` |
| Headlines, summaries | `--ink` |
| Margin notes, hero lead | `--ink-2` |
| Source lines, "Posted as", footer, `/ 10` | `--ink-3` (umber `Label`) |
| Score numerals | `--espresso` |
| Links | `--accent` |
| Interest badges | the interest's pastel, text `--on-cat` |
| Discussion-only and source-failure badges | `--warning` dot |

Contrast against the surface the text sits on (WCAG 2.1):

| Pair | Light | Dark | Needed |
| --- | --- | --- | --- |
| `--ink` on `--surface` | 14.5:1 | 13.0:1 | 4.5:1 |
| `--ink-2` on `--surface` | 8.7:1 | 9.0:1 | 4.5:1 |
| `--ink-3` on `--paper` | 4.9:1 | 6.1:1 | 4.5:1 |
| `--accent` on `--surface` | 5.7:1 | 8.2:1 | 4.5:1 |
| `--espresso` on `--paper` | 10.6:1 | 11.5:1 | 3:1 (large) |
| `--on-cat` on pastels used | 9.5:1 or more | 6.1:1 or more | 4.5:1 |

Interest colours: each entry in `interests` may set `color` to one of umber's pastels (`lavender`, `mint`, `blue`, `apricot`, `cyan`, `coral`, `rose`, `acid`). Entries without one are assigned the least-used pastel so far, ties broken by that order, so colours repeat only once all eight are in use. There is no limit on the number of interests, and two interests may share a pastel.

### Typography

umber sets no font; components inherit the app's.

| Family | Use | Weights | Source |
| --- | --- | --- | --- |
| Sentient | Date, headlines, score numerals, margin notes | 500, 700, italic 400 | Self-hosted WOFF2 from Fontshare. The ITF Free Font License permits self-hosting but not redistribution, so the files are not committed: `npm run fonts` (run automatically before `dev` and `build`) downloads each install's own copy |
| IBM Plex Sans | Everything else | 400, 500, 600 | Self-hosted, or Google Fonts |

Fallbacks: `Sentient, Georgia, serif` and `'IBM Plex Sans', system-ui, sans-serif`. All faces use `font-display: swap`.

| Element | Family | Size | Weight | Line height | Tracking |
| --- | --- | --- | --- | --- | --- |
| Date (Hero title) | Sentient | umber Hero: 52 → 84px | 700 | 0.95 | -0.03em |
| Hero lead (editor line) | Plex | umber Hero: 18 → 20px | 450 | 1.4 | 0 |
| Lead headline (rank 1) | Sentient | `clamp(30px, 4vw, 46px)` | 700 | 1.08 | -0.02em |
| Tier A headline | Sentient | `clamp(26px, 3.4vw, 38px)` | 700 | 1.08 | -0.02em |
| Tier B headline | Sentient | 28px | 700 | 1.08 | -0.02em |
| Tier C headline | Sentient | 22px | 700 | 1.15 | -0.015em |
| Score numeral, tier A / B | Sentient, upright | 84px / 56px | 700 | 0.85 | -0.03em |
| Margin note | Sentient italic | 16px | 400 | 1.45 | 0 |
| Summary, tier A / B / C | Plex | 17px / 16px / 15px | 400 | 1.65 | 0 |
| Labels, badges, links | Plex | umber defaults (12–14px) | 600 | 1.4 | 0 |

Score numerals are upright: umber allows italics only in running text.

### Layout

```
┌ TopBar: ← Yesterday's paper   Daily Newspaper ──────────────┐
│ ┌ Hero ───────────────────────────────────────────────────┐ │
│ │ Monday,                                                 │ │
│ │ 30 November                                             │ │
│ │ Today leans toward LLM internals and Go. Seven stories… │ │
│ │ [LLM internals] [Go and systems] [AI engineering] …     │ │
│ └─────────────────────────────────────────────────────────┘ │
│ [source-failure card, only when a source failed]            │
│ 9 / 10      ┌ Card ─────────────────────────────────────┐   │
│ margin      │ On Hacker News and Lobsters [LLM internals]│   │
│ note        │ image                                     │   │
│             │ Headline / Posted as "…"                  │   │
│             │ summary, tags                             │   │
│             │ links                                     │   │
│             └───────────────────────────────────────────┘   │
│ 8 / 10      ┌ Card (tier B) ─────────────────────────────┐  │
│ ┌ Card (tier C) ─────────┐  ┌ Card (tier C) ─────────┐      │
│ footer                                                      │
└─────────────────────────────────────────────────────────────┘
```

- Content width: umber's `--content-max` (1120px), side padding `--content-pad`, top padding 32px, gap 48px between header, stories and footer.
- Tiers A and B: a flex row with `flex-wrap: wrap`, gap `16px 40px`. Margin column `flex: 0 1 180px`; card `flex: 999 1 460px`. Gap between stories 56px. On narrow screens the margin note wraps above its card.
- Tier C: grid `repeat(auto-fit, minmax(300px, 1fr))`, gap 24px. One column below about 650px.

### Relevance tiers

Stories keep rank order: tiers A and B in one column, then tier C as a grid.

| Tier | Score | Score display | Headline |
| --- | --- | --- | --- |
| A | 9–10 | 84px numeral in the margin, note below | Tier A size; rank 1 uses the lead size |
| B | 7–8 | 56px numeral in the margin, note below | 28px |
| C | from `min_relevance` to 6 | Inline in the card: "**6 / 10.** note" | 22px |

### Components

| Part of the page | umber component | Notes |
| --- | --- | --- |
| Top bar | `TopBar` | `back` = "Yesterday's paper" to the previous edition (omitted on the oldest); `breadcrumb` = "Daily Newspaper" |
| Header | `Hero` | `title` = the date as `{Weekday},` / `{D Month}` in Sentient; `lead` = editor line; children = one pastel `Badge` per interest in `interests` that appears today |
| Source-failure notice | `Card variant="flat"` with a status `Badge` (`status="warning"`, "Source unavailable") | `role="status"`. Copy: "{Source} didn't respond after {N} attempts, so today's paper uses {remaining sources} only." |
| Story (tiers A and B) | `Card` with `data-cat` = the interest's pastel | Parts in order below |
| Story (tier C) | `Card` | Same parts, smaller sizes, score inline |
| Footer | `Label` | "The closer a story matches what you follow, the bigger it's set. Stories scoring under {min_relevance} were left out." |

Story card, in order:

1. `CardMeta`: `Label` with the source line on the left ("On Hacker News and Lobsters", or "On GitHub, {N} new stars today"); pastel `Badge` with the matched interest on the right.
2. Image, when `image` is set: full card width, `aspect-ratio: 1200 / 630`, `object-fit: cover`, bottom border `--edge`, `alt` from the JSON. Nothing when `image` is `null`.
3. `CardHeader`: `CardTitle` (the rewritten title, linked to `url`, in Sentient at the tier's size) and `CardDescription` with `Posted as "{original_title}"`.
4. `CardContent`:
    - A status `Badge` with `status="warning"` reading "Summarized from the comments", only when `grounding` is `discussion_only` (Requirement 6.3).
    - The summary.
    - Tags as outlined status-tone `Badge`s with no dot.
5. `CardFooter`: links. First the source link, labelled by `link_kind`: "Read the post", "Read the paper", "Read the postmortem", "View the repository". Use "Open the original link" when `grounding` is `discussion_only` and a URL exists, and nothing when there is no URL. Then one link per discussion: "{comments} comments and {points} points on {source}".

Margin note (tiers A and B), beside the card: the score in Sentient 700, `--espresso`, followed by ` / 10` as a `Label`; below it `relevance_reason` in Sentient italic, `--ink-2`. Pass 1 writes the reason as a margin note: lead with the matched interest in the reader's words, then why.

### Accessibility

- umber supplies focus rings (3px `--accent`), reduced-motion handling and accessible markup for each component.
- Stories are ordered lists (`<ol>`), so screen readers announce rank.
- The date is the page's only `h1`; story titles are `h2` in tiers A and B and `h3` in tier C.
- Moving between editions is a full page load (see Reader app), so the browser announces the new page.
- Images use `alt` from the JSON, which defaults to "Preview image for {title}".

### Requirement traceability

| Requirement | Where in this design |
| --- | --- |
| 5.1–5.4 Factual titles | `CardTitle` |
| 5.5 Original title | `CardDescription` "Posted as" |
| 6.3 Discussion-only label | Warning status badge |
| 7.1 Tags | Outlined badges |
| 8.1–8.3 Images | Image rules; nothing when absent |
| 9.1–9.3 Story details | `CardMeta` source line, `CardFooter` links |
| 10.2 Relevance reason | Margin note and tier C inline note |
| 10.4, 10.8 Ranked list | Relevance tiers, rank order kept, no section headings |
| 12.2 Source-failure note | Source-failure card |
| 13.1–13.3 Web delivery | Reader app routes, `editions.json` |
| 13.4 Editor line | `Hero` lead from `lean` |
| 13.5 Old editions stay readable | Schema versioning |
| 18.1–18.4 Theme | Theming; umber tokens |
