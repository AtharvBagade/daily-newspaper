# Project structure

How the reader app in `web/` is organised. It follows [bulletproof-react's project structure](https://github.com/alan2207/bulletproof-react/blob/master/docs/project-structure.md), adapted to this app. Where this document and the guide disagree, this document wins.

## Layout

```sh
web
|
+-- docs              # this file and other notes about the app
+-- public            # fixture editions and theme.js, served by `npm run dev` only
+-- scripts           # build tooling: type generation, font download
+-- src
    |
    +-- app           # application layer: what a URL shows, and composing features into the page
    |   +-- routes    # one module per kind of page (edition, missing date, no editions, …)
    |   +-- app.tsx   # main application component: page frame and top bar
    |   +-- router.tsx  # maps the URL to a route
    |   +-- notice.tsx  # the message card shared by the routes that show no edition
    |   +-- styles.css  # page-wide styles: fonts, background, page width
    |
    +-- assets        # static files used across the app, such as fonts
    +-- components    # shared components used across the app
    +-- config        # global configuration
    +-- features      # feature modules (see below)
    +-- hooks         # shared hooks
    +-- lib           # reusable libraries set up for this app, such as the JSON fetcher
    +-- stores        # global state stores
    +-- testing       # test setup, fakes and fixture helpers
    +-- types         # shared types, including the generated schema types
    +-- utils         # shared utility functions, such as number and date wording
    +-- main.tsx      # Vite entry point: mounts app/app.tsx
```

Create a folder only when something goes in it. `config`, `hooks` and `stores` don't exist yet, and that's fine.

## Features

Most code belongs in `src/features/<feature>/`, which holds only that feature's code:

```sh
src/features/<feature>
|
+-- api         # requests for the feature's data, and hooks around them
+-- assets      # static files used only by this feature
+-- components  # components used only by this feature
+-- hooks       # hooks used only by this feature
+-- stores      # state used only by this feature
+-- types       # types used only by this feature
+-- utils       # helpers used only by this feature
```

As with the top level, include only the folders a feature needs.

The app currently has one feature, `edition`: fetching and rendering an edition. A second feature would be something a reader could use on its own, such as an archive page listing every edition.

## Rules

1. **Code flows one way: shared → features → app.** Shared folders (`assets`, `components`, `config`, `hooks`, `lib`, `stores`, `testing`, `types`, `utils`) may be imported from anywhere, but never import from `features` or `app`. Features import from shared folders only. `app` imports from features and shared folders.
2. **Features don't import from each other.** When a page needs two features, compose them in `app`.
3. **No barrel files.** Import from the file that defines the thing (`features/edition/api/get-edition`), never from an `index.ts` that re-exports a folder. Barrels defeat Vite's tree shaking.
4. **Keep code with the feature until something else needs it.** Move it to a shared folder when a second feature or `app` needs it, not before.
5. **File and folder names are kebab-case** (`get-edition.ts`, `margin-note.tsx`), as in the guide's examples. Component names inside the files stay PascalCase.
6. **Tests sit next to the code they test** (`format.test.ts` beside `format.ts`). Snapshots go in the `__snapshots__` folder Vitest creates beside them. Shared test setup and fakes go in `src/testing`.
7. **CSS sits next to what it styles.** Page-wide rules (fonts, body, page width) go in `app/styles.css`. A feature's styles go in its own folder, imported by the component that uses them.

## Rules specific to this app

- **Each schema version is its own folder inside the `edition` feature:** `features/edition/versions/v<N>/`, holding that version's components and wording. `features/edition/components/edition.tsx` picks the renderer by `schema_version`. Never delete an old version's folder: old editions must stay readable (Requirement 13.5).
- **Generated types live in `src/types/generated/v<N>/`.** Never edit them by hand. Change the pydantic models, then run `uv run python -m newspaper.schema` and `npm run types`.
- **umber-react is the component library.** Use its components directly in features. Wrap one in `src/components` only to add behaviour this app shares, never just to rename it.
- **There is no client-side router.** Moving between editions is a full page load (`design.md`, Reader app). `app/router.tsx` reads `window.location` once and chooses a route. Don't add a routing library or in-app navigation.
- **Data comes from static JSON files.** Requests for an edition and for `editions.json` live in `features/edition/api/`, built on the shared fetcher in `lib/`. Deciding what a URL shows (latest edition, missing date, failure) is the app layer's job, in `app/router.tsx` and `app/routes/`.

## Enforcing the rules

`eslint.config.js` enforces rules 1 and 2 with `import/no-restricted-paths` from `eslint-plugin-import`:

- Each folder in `src/features/` gets a zone that stops it from importing from another feature. A new feature is covered as soon as its folder exists.
- Features may not import from `src/app`.
- Shared folders may not import from `src/features` or `src/app`.

Run `npm run lint`. `npm test` also runs these rules over `src/` (`eslint.config.test.ts`), so a violation fails the tests too.

Babel parses the TypeScript for ESLint, because typescript-eslint doesn't support TypeScript 7 yet. These rules only need the imports, not type information. When typescript-eslint supports TypeScript 7, switch to its parser.

Rules 3 to 7 (barrel files, keeping code with its feature, kebab-case names, where tests and CSS go) are checked in review.
