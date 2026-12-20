#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "PyYAML",
# ]
# ///
"""Check a library against its collected pages: coverage, exact values, sources and links."""
import argparse
import json
import re
import sys
from pathlib import Path

import yaml

TYPES = ("how-to", "rule", "guideline", "example", "reference")


def _plain(text):
    """Drop Markdown backslash escapes and collapse whitespace."""
    return " ".join(re.sub(r"\\([!-/:-@\[-`{-~])", r"\1", text).split())


def _split(text):
    match = re.match(r"---\n(.*?)\n---\n?(.*)", text, re.S)
    if not match:
        return None, text
    try:
        meta = yaml.safe_load(match.group(1))
    except yaml.YAMLError:
        return None, match.group(2)
    return (meta if isinstance(meta, dict) else None), match.group(2)


def _values(body):
    """Every fenced code block (as a contiguous snippet) and inline code span."""
    fence = re.compile(r"^[ \t]*(```+|~~~+)[^\n]*\n(.*?)^[ \t]*\1[ \t]*$", re.S | re.M)
    blocks = [_plain(match.group(2)) for match in fence.finditer(body)]
    inlines = [_plain(m.group(2)) for m in re.finditer(r"(`+)(.+?)\1", fence.sub("", body))]
    return [v for v in blocks + inlines if v]


def _found(value, page):
    left = r"(?<![A-Za-z0-9])" if value[0].isalnum() else ""
    right = r"(?![A-Za-z0-9])" if value[-1].isalnum() else ""
    return re.search(left + re.escape(value) + right, page) is not None


def check(build, library, issues=None):
    build, library = Path(build), Path(library)
    manifest = json.loads((build / "manifest.json").read_text())["pages"]
    collected = {p["url"]: p for p in manifest if p["status"] == "collected"}
    text = {url: _plain((build / p["file"]).read_text()) for url, p in collected.items()}
    skip_path = build / "skipped.json"
    skipped = json.loads(skip_path.read_text()) if skip_path.exists() else {}
    failures, used, linked, by_issue = [], {}, set(), {i: [] for i in issues or {}}
    index_links, entry_sources = {}, {}
    folder_sources, source_folders = {}, {}

    for path in sorted(library.rglob("*.md")):
        for link in re.findall(r"\]\(([^)#\s]+)", re.sub(r"(`+).+?\1", "", path.read_text(), flags=re.S)):
            if re.match(r"[a-z]+:", link):
                continue
            target = (library / link[1:]) if link.startswith("/") else path.parent / link
            if not target.exists():
                failures.append(
                    f"{path.relative_to(library)}: broken link {link} "
                    "(fix the relative path or create the target file)"
                )
            elif path.name == "index.md":
                resolved = target.resolve()
                linked.add(resolved)
                index_links.setdefault(path.resolve(), set()).add(resolved)

    root = library / "index.md"
    meta = _split(root.read_text())[0] if root.exists() else None
    if not meta or meta.get("okf_version") != "0.3":
        failures.append('index.md: must declare okf_version: "0.3" in YAML frontmatter')

    for path in sorted(library.rglob("*.md")):
        if path.name == "index.md":
            continue
        name = path.relative_to(library).as_posix()
        meta, body = _split(path.read_text())
        if len(path.relative_to(library).parts) != 3:
            failures.append(f"{name}: entries must sit at library/<source>/<topic>/<entry>.md")
        if meta is None:
            failures.append(f"{name}: missing or invalid YAML frontmatter (wrap key: value lines in ---)")
            continue
        if path.resolve() not in linked:
            failures.append(f"{name}: not listed in any index.md (add a Markdown link from root or topic index.md)")
        if meta.get("type") not in TYPES:
            failures.append(f"{name}: type must be one of {', '.join(TYPES)}")
        sources = meta.get("sources") if isinstance(meta.get("sources"), list) else []
        cited = [s.get("resource") for s in sources if isinstance(s, dict)]
        if not cited:
            failures.append(f"{name}: no sources (add sources: with at least one collected resource URL)")
        entry_sources[path.resolve()] = [u for u in cited if u in collected]
        owners = {collected[u].get("source") for u in cited if u in collected} - {None, ""}
        folder = path.relative_to(library).parts[0]
        if len(owners) > 1:
            failures.append(f"{name}: cites pages from more than one source: {', '.join(sorted(owners))}")
        for owner in owners:
            folder_sources.setdefault(folder, set()).add(owner)
            source_folders.setdefault(owner, set()).add(folder)
        for url in cited:
            if url in collected:
                used.setdefault(url, []).append(name)
            else:
                failures.append(f"{name}: source is not a collected page in manifest.json: {url}")
        for value in _values(body):
            if not any(_found(value, text[url]) for url in cited if url in text):
                failures.append(
                    f"{name}: value not in cited pages: {value} "
                    "(match the source verbatim, cite the missing source, or remove the claim)"
                )
        raw_issues = meta.get("x-context-library-issues")
        if raw_issues is None:
            raw_issues = meta.get("x-issues")
        for issue in raw_issues or []:
            if issues is not None and issue not in issues:
                failures.append(f"{name}: unknown issue id: {issue}")
            elif issues is not None:
                by_issue[issue].append(name)

    for owner, folders in source_folders.items():
        if len(folders) > 1:
            failures.append(f"source {owner} is split across folders: {', '.join(sorted(folders))}")
    for folder in sorted({p.relative_to(library).parts[0] for p in library.rglob("*.md") if len(p.relative_to(library).parts) > 1}):
        target = (library / folder / "index.md").resolve()
        if target not in index_links.get(root.resolve(), set()):
            failures.append(f"root index.md must link {folder}/index.md (one line per source folder)")

    def _index_sources(idx_path, seen=None):
        seen = seen if seen is not None else set()
        if idx_path in seen:
            return set()
        seen.add(idx_path)
        urls = set()
        for target in index_links.get(idx_path, set()):
            if target in entry_sources:
                urls.update(entry_sources[target])
            elif target.name == "index.md":
                urls.update(_index_sources(target, seen))
        return urls

    for path in sorted(library.rglob("index.md")):
        name = path.relative_to(library).as_posix()
        _, body = _split(path.read_text())
        candidate_urls = _index_sources(path.resolve()) or set(collected)
        for value in _values(body):
            if not any(_found(value, text[url]) for url in candidate_urls if url in text):
                failures.append(
                    f"{name}: index value not in linked source pages: {value} "
                    "(verify against sources or avoid backticking invented text)"
                )

    unaccounted = [u for u in collected if u not in used and u not in skipped]
    failures += [f"page neither used nor skipped: {url} (cite it in an entry or add a reason to build/skipped.json)"
                 for url in unaccounted]

    missed = [p for p in manifest if p["status"] == "missed"]
    redirected = [p for p in manifest if p["status"] == "redirected"]
    counts = (f"{len(used)} used, {len([u for u in collected if u in skipped and u not in used])} skipped, "
              f"{len(missed)} missed, {len(unaccounted)} unaccounted")
    if redirected:
        counts += f" ({len(redirected)} redirected)"
    report = ["# Coverage", "", counts, "", "## Used", ""]
    report += [f"- {url}: {', '.join(names)}" for url, names in used.items()]
    report += ["", "## Skipped", ""]
    report += [f"- {url}: {why}" for url, why in skipped.items() if url not in used]
    report += ["", "## Missed", ""] + [f"- {p['url']}: {p['reason']}" for p in missed]
    if redirected:
        report += ["", "## Redirected", ""] + [f"- {p['url']}: {p['reason']}" for p in redirected]
    report += ["", "## Unaccounted", ""] + [f"- {url}" for url in unaccounted]
    if issues is not None:
        report += ["", "## Issues with no entry", ""] + [f"- {i}" for i, names in by_issue.items() if not names]
        (library / "by-issue.json").write_text(json.dumps({i: n for i, n in by_issue.items() if n}, indent=2))
    (build / "coverage.md").write_text("\n".join(report) + "\n")
    return failures


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  uv run scripts/check.py --build build --library library\n"
            "  .venv/bin/python scripts/check.py --build build --library library --issues issues.json"
        ),
    )
    parser.add_argument("--build", required=True, type=Path, help="build directory containing manifest.json")
    parser.add_argument("--library", required=True, type=Path, help="library directory to validate")
    parser.add_argument("--issues", type=Path, help="JSON object of engine issue id to description")
    args = parser.parse_args()
    issues = json.loads(args.issues.read_text()) if args.issues else None
    failures = check(args.build, args.library, issues)
    for failure in failures:
        print(failure)
    print(f"{len(failures)} failures; report: {args.build / 'coverage.md'}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
