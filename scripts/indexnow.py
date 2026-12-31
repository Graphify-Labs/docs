#!/usr/bin/env python3
"""Tell IndexNow which docs pages changed after Mintlify deploys main.

One submission to api.indexnow.org reaches every participating search engine,
including Bing, Yandex, Seznam, Naver and Yep. The key is public; the same
value is served at the root of docs.graphify.com to prove we own the site.

Dry run for a commit range:
    python3 scripts/indexnow.py --before HEAD~1 --after HEAD --dry-run
"""
import argparse
import json
import os
import posixpath
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from urllib.parse import quote, unquote, urlsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOST = "docs.graphify.com"
BASE = "https://" + HOST
KEY = "8436661e28979e003d86a86d191f4a38"
# Mintlify serves custom .txt files only on Enterprise plans.
# A root YAML file containing just the key covers every docs URL.
KEY_LOCATION = f"{BASE}/{KEY}.yaml"
ENDPOINT = "https://api.indexnow.org/indexnow"
MAX_URLS = 10000
WAIT_SECONDS = 15 * 60
POLL_SECONDS = 20
IGNORED = {"README.md", "LICENSE.md", "CHANGELOG.md", "CONTRIBUTING.md", "AGENTS.md"}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def is_pattern(path):
    return "*" in path or ":" in path


def page_path(file):
    page = re.sub(r"\.mdx?$", "", file)
    if page == "index":
        return "/"
    if page.endswith("/index"):
        page = page[:-len("/index")]
    return "/" + page


def url_for(path):
    path = path.strip("/")
    return f"{BASE}/{quote(path, safe='/')}" if path else BASE


def local_path(value):
    """Normalize a docs path or URL. Return None for external or wildcard paths."""
    parts = urlsplit(value)
    if parts.scheme or parts.netloc:
        if parts.scheme not in ("http", "https") or parts.netloc != HOST:
            return None
    elif not value.startswith("/"):
        return None
    path = unquote(parts.path)
    if is_pattern(path):
        return None
    return "/" + path.strip("/") if path.strip("/") else "/"


class Site:
    """Pages and configuration at one commit."""

    def __init__(self, rev):
        self.rev = rev
        entries = []
        for entry in git("ls-tree", "-r", "-z", rev).decode().split("\0"):
            if not entry:
                continue
            meta, name = entry.split("\t", 1)
            _, kind, sha = meta.split()
            if kind == "blob" and (name == "docs.json" or name.endswith((".md", ".mdx"))):
                entries.append((name, sha))
        data = subprocess.run(
            ["git", "cat-file", "--batch"], cwd=ROOT, check=True, capture_output=True,
            input="".join(sha + "\n" for _, sha in entries).encode(),
        ).stdout
        self.files = {}
        offset = 0
        for name, _ in entries:
            end = data.index(b"\n", offset)
            size = int(data[offset:end].split()[2])
            self.files[name] = data[end + 1:end + 1 + size].decode("utf8", "replace")
            offset = end + 1 + size + 1

        self.config = json.loads(self.files.get("docs.json", "{}"))
        nav = set()

        def walk(node):
            if isinstance(node, list):
                for item in node:
                    walk(item)
            elif isinstance(node, dict):
                if node.get("hidden") is True:
                    return
                for k, v in node.items():
                    if k in ("pages", "root"):
                        for p in v if isinstance(v, list) else [v]:
                            if isinstance(p, str):
                                nav.add(re.sub(r"\.mdx?$", "", p).lstrip("/"))
                            else:
                                walk(p)
                    else:
                        walk(v)

        walk(self.config.get("navigation", {}))
        index_all = self.config.get("seo", {}).get("indexing") == "all"
        self.indexable = set()
        for file, text in self.files.items():
            if not self.is_public_candidate(file):
                continue
            page = re.sub(r"\.mdx?$", "", file)
            if not index_all and page not in nav:
                continue
            fm = re.match(r"---\r?\n(.*?)\r?\n---", text, re.S)
            front = fm.group(1) if fm else ""
            if re.search(r"^(?:noindex|hidden|draft):\s*['\"]?true['\"]?\s*(?:#.*)?$", front, re.M | re.I):
                continue
            if re.search(r"^\s*['\"]?robots['\"]?:\s*['\"]?[^'\n]*noindex", front, re.M | re.I):
                continue
            self.indexable.add(file)
        self.paths = {page_path(f) for f in self.indexable}

        self.redirects = {}
        for r in self.config.get("redirects", []):
            self.redirects[r.get("source", "")] = r

    @staticmethod
    def is_public_candidate(file):
        if not file.endswith((".md", ".mdx")) or file in IGNORED:
            return False
        if file.startswith(("snippets/", "drafts/", "scripts/")) or file.endswith(".draft.mdx"):
            return False
        return not any(part.startswith(".") for part in file.split("/"))

    def depends_on(self, snippet_files):
        """Pages that import any of the changed snippets, including nested snippets."""
        affected = set(snippet_files)
        imports = {}
        pattern = re.compile(r"""^\s*(?:import|export)\s.*?['"]([^'"]+)['"]""", re.M)
        for file, text in self.files.items():
            targets = set()
            for ref in pattern.findall(text):
                if ref.startswith("/"):
                    target = posixpath.normpath(ref.lstrip("/"))
                elif ref.startswith("."):
                    target = posixpath.normpath(posixpath.join(posixpath.dirname(file), ref))
                else:
                    continue
                targets.add(target)
                if not target.endswith((".md", ".mdx")):
                    targets.update((target + ".mdx", target + ".md"))
            imports[file] = targets
        changed = True
        while changed:
            changed = False
            for file, targets in imports.items():
                if file not in affected and targets & affected:
                    affected.add(file)
                    changed = True
        return affected - set(snippet_files)


def changed_urls(before, after):
    old, new = Site(before), Site(after)
    files = set(filter(None, git(
        "diff", "--name-only", "--no-renames", "-z", before, after
    ).decode().split("\0")))
    snippets = {f for f in files if f.startswith("snippets/") and f.endswith((".md", ".mdx"))}
    if snippets:
        files |= old.depends_on(snippets) | new.depends_on(snippets)

    paths = {}

    def add(path):
        if path is not None:
            paths[path] = None

    def add_destination(site, redirect):
        dest = local_path(redirect.get("destination", ""))
        seen = set()
        while dest is not None and dest not in site.paths and dest not in seen:
            seen.add(dest)
            match = next((r for r in site.config.get("redirects", [])
                          if local_path(r.get("source", "")) == dest), None)
            if not match:
                break
            dest = local_path(match.get("destination", ""))
        if dest in new.paths:
            add(dest)

    # Deleted pages are included so search engines revisit them and see a 404
    # or the redirect to their replacement.
    for file in sorted(files):
        if file in old.indexable or file in new.indexable:
            add(page_path(file))

    # Adding, removing or hiding a page in docs.json changes whether it is indexed.
    for file in sorted(old.indexable ^ new.indexable):
        add(page_path(file))

    for path in list(paths):
        for r in new.config.get("redirects", []):
            if local_path(r.get("source", "")) == path and path not in new.paths:
                add_destination(new, r)

    for source in dict.fromkeys([*old.redirects, *new.redirects]):
        prev, curr = old.redirects.get(source), new.redirects.get(source)
        if prev == curr:
            continue
        source_path = local_path(source)
        if source_path is None:
            # Wildcard redirects apply to the concrete pages already found above.
            continue
        add(source_path)
        for site, redirect in ((old, prev), (new, curr)):
            if redirect:
                add_destination(site, redirect)

    urls = [url_for(p) for p in paths]
    # The agent index changes when pages are added, removed or retitled.
    if "llms.txt" in files:
        urls.append(BASE + "/llms.txt")
    return list(dict.fromkeys(urls))


def request(url, data=None, headers=None):
    h = {"User-Agent": "graphify-docs-indexnow"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=15) as res:
            return res.status, res.read().decode("utf8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf8", "replace")


def github(path):
    api = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    status, body = request(api + path, headers=headers)
    if status in (401, 403) and token:
        # The repository is public, so its deployment checks can also be read without a token.
        headers.pop("Authorization")
        status, body = request(api + path, headers=headers)
    if status != 200:
        raise RuntimeError(f"GitHub returned {status} for {path}")
    return json.loads(body)


def deployed(repo, sha):
    data = github(f"/repos/{repo}/commits/{sha}/check-runs?check_name=Mintlify%20Deployment&per_page=100")
    checks = [c for c in data.get("check_runs", [])
              if c.get("name") == "Mintlify Deployment" and (c.get("app") or {}).get("slug") == "mintlify"]
    if any(c.get("status") == "completed" and c.get("conclusion") == "success" for c in checks):
        return True, "success"
    if checks:
        latest = checks[0]
        return False, latest.get("conclusion") or latest.get("status")
    return False, "missing"


def wait_for_deploy(sha):
    repo = os.environ.get("GITHUB_REPOSITORY", "Graphify-Labs/docs")
    deadline = time.monotonic() + WAIT_SECONDS
    reason = "not checked"
    while True:
        try:
            ok, state = deployed(repo, sha)
            reason = f"Mintlify deployment for {sha[:7]}: {state}"
            if not ok:
                # Mintlify skips a deployment when a newer commit replaces it.
                # A later successful deployment of main includes this commit.
                commits = github(f"/repos/{repo}/commits?sha=main&per_page=30")
                shas = [c["sha"] for c in commits]
                if sha in shas:
                    for newer in shas[:shas.index(sha)][:5]:
                        newer_ok, _ = deployed(repo, newer)
                        if newer_ok:
                            ok = True
                            print(f"Later commit {newer[:7]} is live and includes {sha[:7]}.")
                            break
            if ok:
                status, body = request(KEY_LOCATION)
                if status == 200 and body.strip() == KEY:
                    print(f"Mintlify deployment is live and {KEY_LOCATION} serves the key.")
                    return
                reason = f"{KEY_LOCATION} returned {status} without the expected key"
        except (OSError, RuntimeError, ValueError) as e:
            reason = str(e)
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out waiting for the docs deploy. Nothing submitted. Last check: {reason}")
        print(f"Waiting for deploy. {reason}", flush=True)
        time.sleep(POLL_SECONDS)


def sitemap_urls(url=BASE + "/sitemap.xml", depth=0):
    status, body = request(url)
    if status != 200:
        raise RuntimeError(f"{url} returned {status}")
    root = ET.fromstring(body)
    is_index = root.tag.split("}")[-1] == "sitemapindex"
    urls = []
    for entry in root:
        loc = next((child.text.strip() for child in entry
                    if child.tag.split("}")[-1] == "loc" and child.text), None)
        if not loc:
            continue
        parts = urlsplit(loc)
        if parts.scheme != "https" or parts.netloc != HOST:
            continue
        if is_index:
            if depth == 0:
                urls.extend(sitemap_urls(loc, depth + 1))
        else:
            urls.append(loc)
    urls = list(dict.fromkeys(urls))
    if depth == 0 and not urls:
        raise RuntimeError("No docs URLs found in the sitemap. Nothing submitted.")
    return urls


def submit(urls):
    failed = False
    for start in range(0, len(urls), MAX_URLS):
        batch = urls[start:start + MAX_URLS]
        payload = json.dumps({
            "host": HOST,
            "key": KEY,
            "keyLocation": KEY_LOCATION,
            "urlList": batch,
        }).encode()
        try:
            status, body = request(ENDPOINT, data=payload,
                                   headers={"Content-Type": "application/json; charset=utf-8"})
            print(f"IndexNow: submitted {len(batch)} URLs, HTTP {status}. Response: {body or '(empty)'}")
            # 200 means accepted. 202 means accepted while the key is being checked.
            if status not in (200, 202):
                failed = True
        except OSError as e:
            print(f"::error::IndexNow request failed: {e}", file=sys.stderr)
            failed = True
    if failed:
        raise RuntimeError("IndexNow did not accept every batch. The live docs site is unaffected.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--before", default=os.environ.get("BEFORE_SHA"))
    parser.add_argument("--after", default=os.environ.get("AFTER_SHA") or "HEAD")
    parser.add_argument("--all", action="store_true", help="Submit every page in the sitemap")
    parser.add_argument("--dry-run", action="store_true", help="List URLs without submitting them")
    args = parser.parse_args()

    if args.all:
        if not args.dry_run:
            wait_for_deploy(git("rev-parse", args.after).decode().strip())
        urls = sitemap_urls()
    else:
        if not args.before or set(args.before) == {"0"}:
            raise RuntimeError("No previous commit to compare with. Nothing submitted.")
        args.after = git("rev-parse", args.after).decode().strip()
        urls = changed_urls(args.before, args.after)

    if not urls:
        print("No indexed docs pages changed. Nothing submitted.")
        return
    print(f"{len(urls)} URL(s) for IndexNow:")
    for u in urls:
        print(u)
    if args.dry_run:
        print("Dry run. Nothing submitted.")
        return
    if not args.all:
        wait_for_deploy(args.after)
    submit(urls)


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, subprocess.CalledProcessError, OSError, ValueError) as e:
        print(f"::error::{e}", file=sys.stderr)
        sys.exit(1)
