# Implementation Plan

> Language: Python 3.12 with `uv`. The plan assumes each source is an MCP server that the orchestrator calls from code, SQLite storage, and two LLM passes (per-story summary, then an editor). Revise it when the architecture section of `design.md` is settled.

Work top to bottom. A task is done when its tests pass. Tests never call live APIs or live models; use recorded responses and stubbed model output.

The renderer comes first, built against fixture data, so the page can be seen and refined before any backend exists. Later tasks produce the same data from real sources.

- [x] 1. Build the renderer against fixture data
  - 1.1 Create the `uv` project, package layout and a test runner.
    - _Requirements: 14.5_
  - 1.2 Define the models the renderer consumes:
    - The story card, in two parts. The LLM-written part: title of at most 90 characters, summary, 3–6 tags, relevance 0–10, relevance reason, matched interests (named from the interest profile, used for the editor line) and source-link label. The code-set part: original title, grounding (`article`, `readme` or `discussion_only`: which text the summary was written from), image URL, source line data, and links with comment and point counts.
    - The edition: date, ready time, editor-line inputs, ranked stories, source-failure notes and theme.
    - These are the models the pipeline fills later; keep the LLM-written part as its own model so it can serve as the summary pass's output schema.
    - _Requirements: 5.4, 6.1, 7.1, 10.1, 10.2_
  - 1.3 Write a fixture edition as JSON covering every case in `design.md`: all three relevance tiers, a story on two sources, a GitHub repository, a GitHub repository also posted on Hacker News, stories with and without images, a discussion-only summary and a source failure.
    - _Requirements: 4.3, 6.3, 8.3, 12.2_
  - 1.4 Build the Jinja2 templates to `design.md`: colour tokens as CSS custom properties, self-hosted Sentient and IBM Plex Sans, header with editor line, story tiers by relevance with margin notes, tier C cards, source-failure notice and footer. Render one ranked list with no section headings.
    - _Requirements: 5.5, 8.3, 9.1, 9.2, 9.3, 10.2, 10.8, 12.2, 13.4_
  - 1.5 Apply the theme: write `data-theme` on `<html>` for `light` or `dark`, omit it for `system`, and switch tokens with `prefers-color-scheme`. Check both themes against the contrast table in `design.md`.
    - _Requirements: 18.2, 18.3, 18.4_
  - 1.6 Add a way to render the fixture to a local folder for previewing, e.g. `python -m newspaper.render fixtures/edition.json out/`.
  - 1.7 Write snapshot tests of the rendered HTML for the fixture in both themes.

- [ ] 2. Implement configuration loading and the CLI
  - Define the configuration model: ready time and timezone, lead time, settle window, per-source enable flag and minimum popularity, minimum relevance, maximum stories, interest profile, exclusions, the two model settings, retry settings (attempts for source and model calls, run retry attempts and delay), and the default theme (`system`, `light` or `dark`, default `system`).
  - Read secrets only from environment variables.
  - Fail at startup with a message naming the invalid setting.
  - Add `config.example.yaml`.
  - Add a CLI entry point `newspaper run --date YYYY-MM-DD` that runs the pipeline for one date and replaces any existing edition for that date.
  - Write tests for a valid config, a missing required field and an invalid value.
  - _Requirements: 1.2, 1.6, 1.7, 2.3, 3.4, 3.5, 10.5, 10.6, 14.1, 14.2, 14.3, 15.2, 17.1, 17.2, 17.4, 18.1_

- [ ] 3. Create the storage layer
  - Create the `stories`, `items` and `editions` tables on startup if missing.
  - Add functions to insert items idempotently, attach items to stories, mark stories as published in an edition, and record edition status and notes.
  - Add a lookup for items and story summaries already completed for a date, so a retried run can skip them.
  - Write tests showing that re-running the same date does not duplicate rows.
  - _Requirements: 1.7, 4.1, 11.1, 17.5_

- [ ] 4. Define the source contract
  - Define the shared `Item` model and the `list_items(since, until, min_score, limit)` tool contract every source server must expose.
  - Write a reusable contract test any source server can run against itself.
  - _Requirements: 16.1_

- [ ] 5. Build the Hacker News source server
  - 5.1 Implement `list_items` using the Algolia HN Search API, returning only items inside the window and above the minimum score.
    - _Requirements: 2.1, 3.1, 3.2, 3.5_
  - 5.2 Implement `get_comments` using the HN Firebase API, capped in size.
    - _Requirements: 3.2, 6.3_
  - 5.3 Pass the contract test from task 4 using recorded API responses.
    - _Requirements: 16.1_

- [ ] 6. Implement the fetch step in the orchestrator
  - Compute the coverage window from the edition's ready time, not the current time.
  - Launch each enabled source server from configuration and call `list_items` with the coverage window.
  - Retry temporary failures with exponential backoff up to the configured attempts; do not retry permanent errors such as invalid credentials; log each retry.
  - Store returned items.
  - When a server fails, record it in the edition notes and continue with the others; when all fail, stop and log without publishing.
  - Log each source failure to stdout with its kind (temporary or permanent), attempts and reason; the edition only records which sources failed.
  - Write tests with one failing stub server, a server that fails once then succeeds, and all servers failing.
  - _Requirements: 2.1, 2.2, 3.4, 12.1, 12.2, 12.3, 16.1, 17.1, 17.6, 17.7_

- [ ] 7. Implement link canonicalization and grouping
  - Canonicalize URLs: lowercase host, strip `www.`, tracking parameters, trailing slash and fragment; reduce GitHub URLs to `github.com/<owner>/<repo>`.
  - Group items with the same canonical URL into one story; items without a link become their own story.
  - Write table-driven tests for canonicalization and grouping.
  - _Requirements: 4.1, 4.2, 4.3, 4.4_

- [ ] 8. Implement the filter step
  - Drop items below their source's minimum popularity.
  - Drop stories already published in an earlier edition.
  - _Requirements: 3.5, 11.1_

- [ ] 9. Implement the enrich step
  - Fetch article text for linked stories and the top comments for each discussion, both truncated.
  - Read the article's preview image if it declares one; never generate images.
  - Set each story's grounding from what was actually fetched: `article` when the article text was extracted, `readme` for a GitHub repository whose README was fetched, otherwise `discussion_only`. Grounding is set here by code and never by the model.
  - Write tests for each grounding value, including an article that fails to fetch.
  - _Requirements: 6.3, 8.1, 8.3, 8.4_

- [ ] 10. Implement the per-story summary pass
  - 10.1 Use the LLM-written part of the story card from task 1.2 as the model's output schema. Grounding is not in it; the prompt states which text the summary is based on so the model can phrase it accordingly.
    - _Requirements: 5.4, 6.1, 7.1, 10.1, 10.2_
  - 10.2 Write the prompt with the title, summary, tag and relevance rules, including exclusions scoring 0 and the discussion-only label. Write the relevance reason as a margin note, as `design.md` describes.
    - _Requirements: 5.1, 5.2, 5.3, 6.2, 6.3, 10.3_
  - 10.3 Supply the existing tag vocabulary (most-used 200 tags) in the prompt so tags are reused.
    - _Requirements: 7.2, 7.3_
  - 10.4 Call the model through an OpenAI-compatible client. Retry temporary errors with exponential backoff; on invalid output, retry once with the validation error, then skip the story and log it.
    - _Requirements: 12.4, 15.1, 17.2, 17.3, 17.6, 17.7_
  - 10.5 Skip stories that already have a summary for this date, so a retried run does not redo them.
    - _Requirements: 17.5_

- [ ] 11. Publish editions through the renderer
  - Build the edition model from stored stories and edition notes, including the editor line computed from the interests the published stories match most often.
  - Render with the task 1 templates to `/YYYY-MM-DD/` and point the site root at the latest edition, keeping earlier editions in place.
  - Show the source-failure notice from the edition notes.
  - _Requirements: 12.2, 13.1, 13.2, 13.3, 13.4_

- [ ] 12. Checkpoint: end-to-end with Hacker News only
  - Run `newspaper run --date` against recorded HN data and stubbed model output and check the generated page by hand.

- [ ] 13. Build the GitHub source server
  - 13.1 Implement `list_items` with the GitHub Search API for repositories created or pushed in the window.
    - _Requirements: 3.1, 3.2_
  - 13.2 Store daily star snapshots and set the item score to stars gained in the last 24 hours; on the first run, use stars divided by repository age in days.
    - _Requirements: 3.3_
  - 13.3 Return the repository's social preview image, and implement `get_readme` capped in size.
    - _Requirements: 6.2, 8.2_
  - 13.4 Pass the contract test from task 4.
    - _Requirements: 16.1_

- [ ] 14. Build the Lobsters source server
  - Implement `list_items` from the hottest and newest JSON endpoints, filtering by creation time, and `get_comments` from the story JSON.
  - Pass the contract test from task 4.
  - Write a test where the same link appears on HN and Lobsters and renders as one story with both discussion links.
  - _Requirements: 3.1, 3.2, 4.1, 4.3, 16.1_

- [ ] 15. Implement ranking and the editor pass
  - Drop stories below the minimum relevance and cap at the maximum story count, without padding.
  - Order by relevance with popularity as the tie-breaker.
  - Give the editor model the surviving cards and the sources' drill-down tools, with a cap on tool calls; it may reorder and revise cards but must not add stories.
  - Write tests that an excluded story never appears and that an unknown story id from the editor is rejected.
  - _Requirements: 10.3, 10.4, 10.5, 10.6, 10.7, 15.1, 15.2_

- [ ] 16. Add scheduling and run retries
  - Run a long-lived process that starts each day's run at the ready time minus the lead time, in the configured timezone, picking up changed values from the next run.
  - Log each run's start, finish and duration; if it finishes after the ready time, publish then and log how late it was. Until then the root keeps showing the previous edition.
  - If a run fails before publishing, retry it after the configured delay up to the configured attempts, reusing completed work, and log each retry.
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 17.4, 17.5, 17.7_

- [ ] 17. Package for self-hosting
  - Add a Dockerfile and a Compose file with the newspaper service and a static file server sharing the output volume.
  - Write a README covering configuration, environment variables, starting with one command, and reaching a local model on the host.
  - _Requirements: 14.4, 14.5_

- [ ] 18. Checkpoint: fresh-clone test
  - From a fresh clone, follow only the README, set the lead time to 1 minute and the ready time 3 minutes ahead, and confirm the edition is in the browser by the ready time without manual action.
  - _Requirements: 1.1, 1.2, 14.4, 14.5_
