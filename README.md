<p align="center"><img src="assets/banner.svg" alt="Context Library" width="560"></p>

Turn documentation websites and PDFs into a Markdown library that your app's agent reads instead of searching the web. It works offline and covers only what your app needs.

```sh
npx skills add ryukk15/context-library --skill context-library
```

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

## Installation (30-second setup)

Pick one method per agent. A plugin updates itself. `npx skills` copies editable files into your project, and you update them by hand.

### 1. Get the skill

<details>
<summary><strong>Claude Code</strong></summary>

```bash
claude plugin marketplace add ryukk15/context-library
claude plugin install context-library@context-library
```

Then restart Claude Code. The skill is called `context-library`.

</details>

<details>
<summary><strong>Codex</strong></summary>

```bash
codex plugin marketplace add ryukk15/context-library
codex plugin add context-library@context-library
```

</details>

<details>
<summary><strong>Gemini CLI</strong> (manual updates)</summary>

```bash
gemini skills install https://github.com/ryukk15/context-library.git --path skills/context-library
```

Re-run the command to update.

</details>

<details>
<summary><strong>Cursor, GitHub Copilot, OpenCode, Windsurf and others</strong> (manual updates)</summary>

```bash
npx skills@latest add ryukk15/context-library --skill context-library
```

The installer asks which agent to install for. Update with `npx skills@latest update`.

</details>

<details>
<summary><strong>Any other agent, or by hand</strong></summary>

Copy the `skills/context-library/` folder into the folder your agent reads skills from, for example `.claude/skills/` or `.agents/skills/`. If your agent has no skills folder, paste the contents of `SKILL.md` into its instructions file and keep the `scripts/` and `references/` folders next to it.

</details>

The skill needs Python 3.10+ and network access for websites. It installs its own dependencies (`skills/context-library/scripts/requirements.txt`).

### 2. Build your first library

In your project, tell your agent:

> Build a context library from https://example.com/docs. My app will be asked: "how do I do X?"

It asks for anything missing, collects the pages, writes the entries, checks that nothing was dropped, and tells you what it covers. You can also point it at a PDF or a folder of Markdown files.

### 3. Bam, your agent reads it

The skill finishes by connecting your agents. It writes a short block into `AGENTS.md` and imports it from `CLAUDE.md`, so Claude Code, Codex, and any agent that reads `AGENTS.md` answers from `library/` and says so when nothing covers a question. Add more sources any time by asking again; earlier ones are kept.

## Learn more

- [Skill workflow](skills/context-library/SKILL.md)
- [Library specification](skills/context-library/references/library-specification.md)
- [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

## License

[MIT](LICENSE)
