# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Personal site built with Hugo. Site content is in Spanish; code and comments are in English.

## Commands

On the host:

- `make docker`: build the dev container image
- `docker/devel.sh`: start the dev container; run it from the repo root
- `make clean` / `make distclean`: remove build output / also remove `node_modules`

Inside the container (it has `hugo` and `npm`):

- `npm run dev`: dev server on port 8045, drafts included
- `make build`: install npm packages and build into `public/`
- `make check`: `shellcheck`, TypeScript check and `npm audit`
- `./upgrade.py --check`: list outdated dependencies (Hugo, npm, GitHub Actions); without `--check` it upgrades them

There are no tests.

## How it fits together

- **Theme:** the whole theme is in this repo, in `themes/jrmsgit/`. It is not a submodule. `assets/w3css/` at the repo root holds the w3.css copy that the theme loads.
- **CSS and JS:** `layouts/_partials/head/css.html` and `js.html` load them through Hugo. Hugo compiles `main.ts` itself (`js.Build`); npm's TypeScript is only for type checking. Production builds also minify and fingerprint the files.
- **Hugo version:** set only in `hugo/install.sh`, which both the Dockerfile and the deploy workflow use.
- **Deploy:** every push to `master` publishes to GitHub Pages (`.github/workflows/deploy.yaml`). It does not run `make check`.
- **Base URL:** the container and the workflow set `HUGO_BASEURL`, which overrides `baseURL` in `hugo.yaml`.

## Adding a recipe

1. Create `content/recetas/<name>.md`. Copy the front matter of an existing recipe: it needs `type: page`, and the default archetype does not add it.
2. Add a link by hand in `content/recetas.md`. Hugo section pages are turned off in `hugo.yaml`, so there is no automatic list.
