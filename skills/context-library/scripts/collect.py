#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "markitdown[pdf]",
#   "requests",
# ]
# ///
"""Collect documentation pages into build/pages and record each one in build/manifest.json."""
import argparse
import hashlib
import html
import io
import json
import re
import time
from datetime import date
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

import requests
from markitdown import MarkItDown

AGENT = "context-library-collector"
MAX_BYTES = 10 * 1024 * 1024  # 10 MB cap per page avoids downloading huge binaries or archives
MIN_TEXT = 200  # web pages under 200 chars of body text are usually JS shells or empty stubs
TIMEOUT = 30  # seconds per HTTP request so hung hosts fail cleanly
ASSETS = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".ico", ".css", ".js", ".json",
          ".xml", ".zip", ".gz", ".woff", ".woff2", ".mp4", ".webm")
LOCAL = (".md", ".txt", ".html", ".htm", ".pdf")
_AGENT_FRONTMATTER = re.compile(r"\A---\s*\nagent:\s*\n(?:[ \t]+.*\n)+?---\s*\n+", re.M)
_DOC_INDEX_BANNER = re.compile(
    r"\A>[ \t]*##[ \t]*Documentation Index[^\n]*\n(?:>[^\n]*\n)*\s*", re.M | re.I)


def http_fetch(url):
    """Return (status, content type, body). A redirect returns its target as the content type."""
    try:
        with requests.get(url, headers={"User-Agent": AGENT}, timeout=TIMEOUT,
                          allow_redirects=False, stream=True) as response:
            if response.status_code != 200:
                return response.status_code, response.headers.get("Location", ""), b""
            body = bytearray()
            for chunk in response.iter_content(65536):
                body += chunk
                if len(body) > MAX_BYTES:
                    break
            return 200, response.headers.get("Content-Type", ""), bytes(body)
    except requests.RequestException as error:
        return 0, str(error), b""


def _clean(url):
    parts = urlsplit(urldefrag(url)[0])
    return urlunsplit((parts.scheme, parts.netloc.lower(), parts.path or "/", "", ""))


def _scope(url):
    parts = urlsplit(url)
    path = parts.path
    last = path.rsplit("/", 1)[-1]
    if last and "." not in last:
        return parts.netloc, path, path + "/"
    return parts.netloc, path, path.rsplit("/", 1)[0] + "/"


def _in_scope(url, scopes):
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or parts.path.lower().endswith(ASSETS):
        return False
    return any(parts.netloc == host and (parts.path == exact or parts.path.startswith(prefix))
               for host, exact, prefix in scopes)


def _strip_agent_banners(text):
    """Remove leading site-wide agent instruction frontmatter and llms.txt index banners."""
    prev = None
    while prev != text:
        prev = text
        text = _AGENT_FRONTMATTER.sub("", text.lstrip("\ufeff"), count=1)
        text = _DOC_INDEX_BANNER.sub("", text.lstrip(), count=1)
    return text


def _convert(body, suffix):
    if suffix in (".html", ".htm"):
        text = body.decode("utf-8", "replace")
        main = re.search(r"<(main|article)\b.*</\1>", text, re.S | re.I)
        body = ("<html><body>%s</body></html>" % main.group(0) if main else text).encode()
    elif suffix != ".pdf":
        return _strip_agent_banners(body.decode("utf-8", "replace"))
    return _strip_agent_banners(
        MarkItDown().convert_stream(io.BytesIO(body), file_extension=suffix).text_content
    )


def _suffix(url, ctype):
    if "pdf" in ctype:
        return ".pdf"
    if "html" in ctype:
        return ".html"
    if "markdown" in ctype or "text/plain" in ctype or urlsplit(url).path.endswith((".md", ".txt")):
        return ".md"
    return None


def _links(body, base):
    text = body.decode("utf-8", "replace")
    text = re.sub(r"<(pre|code)\b.*?</\1>", "", text, flags=re.S | re.I)  # examples are not links
    text = re.sub(r"(`{3,}|~{3,}).*?\1|`[^`\n]*`", "", text, flags=re.S)
    found = re.findall(r"""<a\b[^>]*?\bhref\s*=\s*["']([^"']+)["']""", text, re.I)
    found += re.findall(r"\]\((https?://[^)\s]+|[^)\s:#]+)\)", text)
    return [_clean(urljoin(base, html.unescape(link))) for link in found]


class _Web:
    def __init__(self, fetch, delay):
        self.fetch, self.delay, self.robots, self.unreadable = fetch, delay, {}, {}

    def get(self, url):
        time.sleep(self.delay)
        status, ctype, body = self.fetch(url)
        if status == 429:
            self.delay = max(self.delay * 2, 1.0) if self.delay else 0
        return status, ctype, body

    def refusal(self, url):
        parts = urlsplit(url)
        return self.unreadable.get(f"{parts.scheme}://{parts.netloc}", "disallowed by robots.txt")

    def allowed(self, url):
        parts = urlsplit(url)
        root = f"{parts.scheme}://{parts.netloc}"
        if root not in self.robots:
            status, detail, body = self.get(root + "/robots.txt")
            rules = RobotFileParser()
            if status == 200:
                rules.parse(body.decode("utf-8", "replace").splitlines())
                self.delay = max(self.delay, float(rules.crawl_delay(AGENT) or 0)) if self.delay else 0
            elif status in (404, 410):
                rules.parse([])
            else:  # unknown rules: do not crawl
                self.unreadable[root] = f"could not read robots.txt ({status or detail})"
                rules.parse(["User-agent: *", "Disallow: /"])
            self.robots[root] = rules
        return self.robots[root].can_fetch(AGENT, url)


def _sitemap(web, root, seen=None):
    seen = seen if seen is not None else set()
    if root in seen or len(seen) > 20 or not web.allowed(root):
        return []
    seen.add(root)
    status, _, body = web.get(root)
    if status != 200:
        return []
    urls = [html.unescape(u.strip()) for u in re.findall(r"<loc>(.*?)</loc>", body.decode("utf-8", "replace"), re.S)]
    pages = [_clean(u) for u in urls if not u.endswith(".xml")]
    for child in (u for u in urls if u.endswith(".xml")):
        pages += _sitemap(web, child, seen)
    return pages


def _name(url):
    return "pages/%s.md" % hashlib.sha256(url.encode()).hexdigest()[:16]


def collect(sources, build, max_pages=200, delay=1.0, fetch=http_fetch):
    build = Path(build)
    (build / "pages").mkdir(parents=True, exist_ok=True)
    manifest_path = build / "manifest.json"
    old = {}
    if manifest_path.exists():
        old = {p["url"]: p for p in json.loads(manifest_path.read_text())["pages"]}
    today, records, redirects, count = date.today().isoformat(), {}, {}, 0

    def keep(url, text):
        nonlocal count
        count += 1
        digest = hashlib.sha256(text.encode()).hexdigest()
        (build / _name(url)).write_text(text)
        before = old.get(url, {}).get("sha256")
        change = "new" if not before else "unchanged" if before == digest else "changed"
        records[url] = {"url": url, "file": _name(url), "sha256": digest, "fetched": today,
                        "status": "collected", "reason": "", "change": change}

    def miss(url, reason, status=None):
        before = old.get(url, {})
        if before.get("sha256") and status is not None and (status in (0, 429) or status >= 500):
            records[url] = {**before, "reason": "refetch failed: " + reason, "change": "unchanged"}
            return
        change = "removed" if before.get("sha256") else "new"
        records[url] = {"url": url, "file": "", "sha256": "", "fetched": today,
                        "status": "missed", "reason": reason, "change": change}

    def read(url, body, suffix, minimum=MIN_TEXT):
        if count >= max_pages:
            return miss(url, "page limit")
        if len(body) > MAX_BYTES:
            return miss(url, "over 10 MB")
        try:
            text = _convert(body, suffix)
        except Exception as error:  # a converter failure is a missed page, not a crash
            return miss(url, f"conversion failed: {error}")
        if len(text.strip()) < minimum:
            return miss(url, "empty content" if minimum == 1 else "empty content (under 200 characters; may need JavaScript)")
        keep(url, text)

    web, queue, scopes = _Web(fetch, delay), [], []
    for source in sources:
        if urlsplit(source).scheme in ("http", "https"):
            cleaned = _clean(source)
            queue.append(cleaned)
            scopes.append(_scope(cleaned))
            continue
        path = Path(source).expanduser()
        files = sorted(path.rglob("*")) if path.is_dir() else [path]
        for file in files:
            url = str(file.resolve())
            if not file.exists():
                miss(url, "not found (only http, https and local paths are accepted)")
            elif file.is_file() and file.suffix.lower() in LOCAL:
                read(url, file.read_bytes(), file.suffix.lower(), minimum=1)

    def key(url):  # a page and its .md twin are one page
        return url.removesuffix(".md").rstrip("/")

    seen_urls = set(queue)
    seen_keys = {key(url) for url in queue}

    def add(url, allow_same_key=False):
        if url in seen_urls or not _in_scope(url, scopes):
            return
        if allow_same_key or key(url) not in seen_keys:
            seen_urls.add(url)
            seen_keys.add(key(url))
            queue.append(url)

    for host_root in {"{0.scheme}://{0.netloc}".format(urlsplit(u)) for u in queue}:
        if web.allowed(host_root + "/llms.txt"):
            status, _, body = web.get(host_root + "/llms.txt")
            if status == 200:
                for url in _links(body, host_root + "/"):
                    add(url)
        for url in _sitemap(web, host_root + "/sitemap.xml"):
            add(url)

    for url in queue:  # grows while links are found
        if count >= max_pages:
            miss(url, "page limit")
            continue
        if not web.allowed(url):
            miss(url, web.refusal(url))
            continue
        status, ctype, body = web.get(url)
        if 300 <= status < 400:
            target = _clean(urljoin(url, ctype))
            same_key = key(target) == key(url)
            if same_key:
                # Expand scope if trailing-slash start URL redirected to its slashless canonical URL.
                scopes.append(_scope(target))
            add(target, allow_same_key=same_key)
            redirects[url] = target
            continue
        if status != 200:
            miss(url, f"HTTP {status}" if status else f"fetch failed: {ctype}", status)
            continue
        suffix = _suffix(url, ctype)
        if not suffix:
            miss(url, f"unsupported content type {ctype}")
            continue
        read(url, body, suffix)
        if suffix != ".pdf":
            for link in _links(body, url):
                add(link)

    collected_keys = {key(u) for u, r in records.items() if r["status"] == "collected"}
    for src, target in redirects.items():
        final, hops = target, {src}
        while final in redirects and final not in hops:
            hops.add(final)
            final = redirects[final]
        if key(final) in collected_keys:
            before = old.get(src, {})
            change = "unchanged" if before.get("status") == "redirected" else "new"
            records[src] = {"url": src, "file": "", "sha256": "", "fetched": today,
                            "status": "redirected", "reason": f"redirected to {target}", "change": change}
        else:
            miss(src, f"redirect to {target}")

    current = {_clean(s) if urlsplit(s).scheme in ("http", "https") else s for s in sources}
    for url, before in old.items():
        if url in records or not before.get("sha256"):
            continue
        if before.get("source") and before["source"] not in current:
            records[url] = {**before, "change": "unchanged"}  # another source, not part of this run
        else:
            miss(url, "no longer found")

    def owner(url):  # the start source this page belongs to
        for source in sources:
            if urlsplit(source).scheme in ("http", "https"):
                if _in_scope(url, [_scope(_clean(source))]):
                    return _clean(source)
            elif url.startswith(str(Path(source).expanduser().resolve())):
                return source
        return ""

    for record in records.values():
        record["source"] = owner(record["url"])

    manifest = {"pages": list(records.values())}
    manifest_path.write_text(json.dumps(manifest, indent=2))
    return manifest


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  uv run scripts/collect.py https://docs.example.com/guide/ --build build\n"
            "  .venv/bin/python scripts/collect.py ./local-docs https://example.com/docs/ --build build --max-pages 50"
        ),
    )
    parser.add_argument("sources", nargs="+", help="start URLs or local files and folders")
    parser.add_argument("--build", required=True, type=Path, help="output build directory")
    parser.add_argument("--max-pages", type=int, default=200, help="maximum pages to collect (default: 200)")
    args = parser.parse_args()
    pages = collect(args.sources, args.build, args.max_pages)["pages"]
    collected = sum(p["status"] == "collected" for p in pages)
    redirected = sum(p["status"] == "redirected" for p in pages)
    missed = sum(p["status"] == "missed" for p in pages)
    print(f"collected {collected}, redirected {redirected}, missed {missed}")
    for page in pages:
        if page["status"] == "missed" or page["change"] in ("changed", "removed"):
            print(f"  {page['change']:8} {page['status']:10} {page['url']} {page['reason']}")


if __name__ == "__main__":
    main()
