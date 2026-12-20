# Library specification

Follow this when writing a library. `scripts/check.py` enforces coverage, links, frontmatter, and exact values.

## Contents

- [Folders](#folders)
- [Index files](#index-files)
- [Entry format](#entry-format)
- [Writing and exact values](#writing-and-exact-values)
- [Disagreements and differing scope](#disagreements-and-differing-scope)
- [skipped.json](#skippedjson)

## Folders

```
library/                       ships with the app
  index.md                     root index: one line per source
  <source>/index.md            the source's index: its entries, grouped under topic headings
  <source>/<topic>/<entry>.md  one entry
  by-issue.json                written by check.py, engine use only
build/                         stays with the developer (do not ship or commit)
  pages/                       collected pages
  manifest.json                written by collect.py (records each page's source)
  skipped.json                 written by you
  coverage.md                  written by check.py
```

- A **source** is one PDF, website or document set: one start URL or path given to `collect.py`. Each source gets its own folder, named after it, for example `complete_guide_to_building_skills`.
- A **topic** is a group of related entries inside a source folder. An **entry** is one note.
- Source folder names use lowercase words joined by underscores. Topic and entry names use lowercase words joined by hyphens.
- Entries sit exactly three levels down: `<source>/<topic>/<entry>.md`. Do not nest topics.
- One source goes in one folder, and an entry cites only pages of its own source. When two sources cover the same subject, write an entry in each and link them.
- Adding a source later keeps the earlier sources' pages in the manifest.

## Index files

The root `index.md` has OKF 0.3 frontmatter and one line per source folder:

```markdown
---
okf_version: "0.3"
title: After Effects knowledge
description: Task-focused notes for adding, stacking, and troubleshooting effects.
---
# After Effects knowledge

- [Adobe After Effects user guide](adobe_after_effects_user_guide/index.md): effects, layers and rendering
```

Each source's `index.md` has no frontmatter. It lists every entry in that source, grouped under `##` topic headings:

```markdown
# Adobe After Effects user guide

## Color and lighting

- [Add a color correction](effects/add-color-correction.md): apply a CC effect to a clip
```

- One entry per line, reusing the entry's `description` phrased in the words a user would ask with.
- If a source has more than about 50 entries, give each topic its own `<topic>/index.md` and link those from the source index. Topic indexes have no frontmatter either.
- Any backticked value inside an `index.md` is verified by `scripts/check.py` against the linked entries' source pages, so backtick only real source values there too.

## Entry format

```markdown
---
type: how-to
title: Add a color correction
description: Apply a color correction effect to a layer and adjust its key settings.
sources:
- resource: https://example.com/docs/color
  title: Color correction
x-context-library-issues: [thin-stroke]
---
# Add a color correction

Use when: the footage needs a color change.

1. Select the layer.
2. Choose `Effect > Color Correction`.
```

- `type` is one of:
  - `how-to`: step-by-step procedure for a task.
  - `rule`: mandatory requirement of a specification, format, or hard platform limit.
  - `guideline`: recommendation, heuristic, or best practice.
  - `reference`: factual lookup table, architecture overview, or capability map.
  - `example`: worked input/output sample.
- `title`: short, clear heading matching the `#` title.
- `description` (recommended): one sentence summarizing the entry, reused in `index.md` so indexes do not drift.
- `sources`: every collected page the entry uses. `resource` must match the URL in `manifest.json` verbatim. Include `title` when known. Include `author` only when the page names a person, team, or tool, using OKF 0.3 actor syntax (`human:<id>`, `team:<id>`, or `<producer>/<version>`); omit `author` on unauthored vendor documentation.
- `x-context-library-issues`: engine issue IDs the entry explains (follows OKF 0.3 `x-<producer>-<name>` convention; `check.py` also accepts `x-issues`). Omit when not building for an engine.
- `Use when:`: states when the entry applies and when it does not if the source says so.

## Writing and exact values

- Write explanations in your own words; do not paste source prose verbatim.
- Put exact source values in backticks so `scripts/check.py` verifies them: commands, flags, menu names, settings, shortcuts, file paths, identifiers, numbers with units (`500 characters`), and bare counts/thresholds (`20`, `3`, `0.5`, `60%`).
- Put only literal source values in backticks. Never backtick invented placeholders or your own example paths.
- When a short example string (such as a model `description` or YAML snippet) is itself the lesson, quote it verbatim in a fenced code block.
- Fenced code blocks are checked as contiguous snippets. You may trim leading/trailing lines from a source block, but do not splice non-adjacent lines into one fence — use separate fenced blocks or inline backticks instead.
- Keep one entry focused on one task or question so the app's agent can read it whole.
- Cross-link related entries with relative Markdown links (`[Name a skill](name-field.md)` or `../skill-format/name-field.md`) instead of repeating shared rules.
- State nothing the cited sources do not say.

## Disagreements and differing scope

Sources can differ in three ways: direct contradiction, one source adding a stricter rule, or one source staying silent on an optional feature. State each view clearly and name who holds it (use plain publisher or document names like "Anthropic", "the specification", or "the agentskills.io guide" when pages have no named author):

```markdown
Both Anthropic and the specification limit `name` to `64 characters`. Anthropic also forbids `anthropic` and `claude`.
```

Choose `type` by the entry's primary nature: keep `rule` when the core content is a hard format requirement with one stricter platform rule, and use `guideline` when sources disagree on style or best practices.

## skipped.json

Every collected page in `build/manifest.json` is either cited by at least one entry or listed in `build/skipped.json` with a reason:

```json
{
  "https://example.com/docs/legal": "legal notice, no user tasks",
  "https://example.com/docs/clients": "collected page holds only a heading and sort controls; JS list did not render"
}
```
