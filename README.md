# Context Library

Turn documentation websites and PDFs into a Markdown library that your app's agent reads instead of searching the web. It uses fewer tokens, works offline, and covers only what your app needs.

```sh
npx skills add ryukk15/context-library --skill context-library
```

Then ask your agent: "Build a context library from https://example.com/docs."

## What you get

```
library/
  index.md                    every source
  <source>/                   one folder per website or PDF
    index.md                  every topic and entry
    <topic>/<entry>.md        one fact, rule or how-to per file
```

A script collects the pages. The model writes the entries. A checker confirms every page is used, skipped with a reason, or reported missing, and that exact values (commands, numbers, names) match the source. Add sources later and the earlier ones are kept.

`connect.py` writes a short block into `AGENTS.md` (and imports it from `CLAUDE.md`), so Claude Code, Codex and other agents that read `AGENTS.md` find the library.

## Install

| Agent | Command |
|---|---|
| Any (skills CLI) | `npx skills add ryukk15/context-library --skill context-library` |
| Claude Code | `claude plugin marketplace add ryukk15/context-library` then `claude plugin install context-library@context-library` |
| Codex | `codex plugin marketplace add ryukk15/context-library` |

The skill needs Python 3 and installs its own dependencies (`skills/context-library/scripts/requirements.txt`).

## Learn more

- [Skill workflow](skills/context-library/SKILL.md)
- [Library specification](skills/context-library/references/library-specification.md)
- [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)
