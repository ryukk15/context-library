#!/usr/bin/env python3
"""Tell coding agents about a library: write a marked block into AGENTS.md and import it from CLAUDE.md."""
import argparse
import os
import re
import sys
from pathlib import Path

START, END = "<!-- context-library:start -->", "<!-- context-library:end -->"


def _sources(library):
    root = (library / "index.md").read_text()
    titles = {Path(href).parent.name: title for title, href in re.findall(r"\[([^\]]+)\]\(([^)\s]+/index\.md)\)", root)}
    lines = []
    for folder in sorted(p for p in library.iterdir() if p.is_dir()):
        entries = [e for e in folder.glob("*/*.md") if e.name != "index.md"]
        lines.append(f"- {titles.get(folder.name, folder.name)} ({len(entries)} entries): `{folder.name}/`")
    return lines


def _put(path, text, block=None):
    old = path.read_text() if path.exists() else ""
    if block and START in old and END in old:
        new = re.sub(re.escape(START) + ".*?" + re.escape(END), lambda _: block, old, flags=re.S)
    elif text and text in old:
        return
    else:
        new = (old.rstrip() + "\n\n" if old.strip() else "") + (block or text) + "\n"
    path.write_text(new)


def connect(library, project):
    library, project = Path(library), Path(project)
    if not (library / "index.md").exists():
        sys.exit(f"{library}/index.md not found: build the library first")
    where = Path(os.path.relpath(library.resolve(), project.resolve())).as_posix()
    block = "\n".join([
        START, "## Knowledge library", "",
        f"Curated notes for this project are in `{where}/`. To answer a question about these subjects, read "
        f"`{where}/index.md`, then the source's `index.md`, then one entry. Answer from those files, and say "
        "so if no entry covers the question.", "", "Sources:", *_sources(library), END])
    _put(project / "AGENTS.md", None, block)
    _put(project / "CLAUDE.md", "@AGENTS.md")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", required=True, type=Path)
    parser.add_argument("--project", type=Path, default=Path("."), help="project root (default: current folder)")
    args = parser.parse_args()
    connect(args.library, args.project)
    print(f"updated {args.project / 'AGENTS.md'} and {args.project / 'CLAUDE.md'}")


if __name__ == "__main__":
    main()
