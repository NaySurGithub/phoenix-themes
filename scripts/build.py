"""Builds the Phoenix Themes catalog.

Collects Discord themes from the BetterDiscord store and GitHub, inlines their
@imports, reads each one with Sunbird's own parser (tools/evaltool), keeps the
ones that color Discord Phoenix, and writes the site's data:

  <out>/data/themes.json     the catalog the page reads
  <out>/t/<id>.theme.css     a self-contained palette for each converted theme

Only the Python standard library is used.
"""

from __future__ import annotations

import argparse
import datetime as dt
import http.client
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from adapt import adapt  # noqa: E402
EVALTOOL = ROOT / "tools/evaltool/target/release/evaltool"
SOURCES = ROOT / "sources.json"
USER_AGENT = "phoenix-themes-catalog (+https://github.com/NaySurGithub/phoenix-themes)"

BD_THEMES = "https://api.betterdiscord.app/v3/store/themes"
MAX_BYTES = 3_000_000
IMPORT_DEPTH = 4

# The tokens that decide whether a theme recolors Phoenix: its surfaces, text,
# icons and accent. A theme setting most of them changes the whole window.
CORE_TOKENS = [
    "background-base-lowest",
    "background-base-lower",
    "background-base-low",
    "background-surface-high",
    "background-surface-higher",
    "background-floating",
    "background-brand",
    "text-default",
    "text-muted",
    "text-strong",
    "text-link",
    "icon-default",
]
FULL_AT = 10
PARTIAL_AT = 4

# The tokens the page's preview paints with.
PREVIEW_TOKENS = CORE_TOKENS + [
    "background-mod-normal",
    "background-mod-subtle",
    "background-modifier-selected",
    "background-modifier-hover",
    "channeltextarea-background",
    "chat-background-default",
    "border-subtle",
    "text-brand",
    "icon-muted",
    "mention-background",
    "interactive-text-active",
    "interactive-text-default",
    "channels-default",
    "mention-foreground",
    "input-placeholder-text-default",
    "status-danger",
    "background-mod-strong",
    "header-primary",
    "header-secondary",
]

# Plain stylesheets that may be themes: shallow, not partials, builds or dependencies.
PLAIN_CSS = re.compile(r"^(?:[^/]+/)?[^/_][^/]*(?<!\.theme)(?<!\.min)\.css$", re.IGNORECASE)
PLAIN_CSS_SKIP = re.compile(r"(^|/)(node_modules|docs?|examples?|tests?|website|site|assets|public|dist|build)/", re.IGNORECASE)
THEME_HEADER = re.compile(r"/\*\*?[\s\S]{0,1500}?@name\s+\S", re.IGNORECASE)

IMPORT_RE = re.compile(
    r"""@import\s+(?:url\(\s*)?["']?([^"')\s;]+)["']?\s*\)?[^;]*;""", re.IGNORECASE
)
FONT_HOSTS = ("fonts.googleapis.com", "fonts.bunny.net", "fonts.cdnfonts.com", "use.typekit.net")
NATIVE_HINT = re.compile(r"\b(phoenix|sunbird)\b", re.IGNORECASE)
# What only a theme written for Phoenix has: a Sunbird shader, or rules on
# Phoenix's element IDs (see Sunbird's docs/element-rules.md).
PHOENIX_ONLY = re.compile(
    r"@shader\s+background|(?:^|[\s,>{}])#(?:sidebar-nav|user-panels|dm-list)\b",
    re.MULTILINE,
)
# A background picture the theme sets (an empty `url('')` slot doesn't count).
IMAGE_VAR = re.compile(r"""--[\w-]*(?:background|wallpaper|bg)[\w-]*\s*:\s*url\(\s*['"]?https?://""", re.IGNORECASE)


def log(*parts: object) -> None:
    print(*parts, file=sys.stderr, flush=True)


# ---------------------------------------------------------------- fetching


class Fetcher:
    def __init__(self, token: str | None) -> None:
        self.token = token
        self.cache: dict[str, str | None] = {}
        self.last_status: int | None = None

    def get(self, url: str, *, github_api: bool = False) -> str | None:
        if url in self.cache:
            return self.cache[url]
        headers = {"User-Agent": USER_AGENT}
        if github_api:
            headers["Accept"] = "application/vnd.github+json"
            if self.token:
                headers["Authorization"] = f"Bearer {self.token}"
        body: str | None = None
        try:
            safe_url = urllib.parse.quote(url, safe=":/?&=%#+@,;~!$'()*[]")
            request = urllib.request.Request(safe_url, headers=headers)
            with urllib.request.urlopen(request, timeout=25) as response:
                body = response.read(MAX_BYTES).decode("utf-8", "replace")
            self.last_status = 200
        except urllib.error.HTTPError as err:
            self.last_status = err.code
            log(f"  fetch failed: {url} ({err})")
        except (OSError, ValueError, http.client.HTTPException) as err:
            self.last_status = None
            log(f"  fetch failed: {url} ({err})")
        self.cache[url] = body
        return body

    def json(self, url: str, *, github_api: bool = False):
        body = self.get(url, github_api=github_api)
        if body is None:
            return None
        try:
            return json.loads(body)
        except json.JSONDecodeError:
            return None


def flatten(fetcher: Fetcher, css: str, base: str, depth: int = 0) -> tuple[str, int]:
    """Replaces every https @import with the sheet it names, recursively."""
    count = 0

    def replace(match: re.Match[str]) -> str:
        nonlocal count
        url = urllib.parse.urljoin(base, match.group(1))
        if not url.startswith("https://"):
            return match.group(0)
        if urllib.parse.urlparse(url).hostname in FONT_HOSTS:
            return ""
        if depth >= IMPORT_DEPTH:
            return ""
        body = fetcher.get(url)
        if body is None:
            return ""
        count += 1
        inner, inner_count = flatten(fetcher, body, url, depth + 1)
        count += inner_count
        return inner

    return IMPORT_RE.sub(replace, css), count


# ---------------------------------------------------------------- sources


def github_raw(repo: str, branch: str, path: str) -> str:
    return f"https://raw.githubusercontent.com/{repo}/{branch}/{urllib.parse.quote(path)}"


def collect_betterdiscord(fetcher: Fetcher) -> list[dict]:
    themes = fetcher.json(BD_THEMES) or []
    out = []
    for theme in themes:
        url = theme.get("latest_source_url")
        if not url:
            continue
        author = theme.get("author") or {}
        out.append(
            {
                "origin": "betterdiscord",
                "url": url,
                "page": "https://betterdiscord.app/theme/" + urllib.parse.quote(theme["name"]),
                "name": theme["name"],
                "author": author.get("display_name") or author.get("github_name"),
                "description": theme.get("description"),
                "downloads": theme.get("downloads") or 0,
                "likes": theme.get("likes") or 0,
                "tags": theme.get("tags") or [],
            }
        )
    log(f"BetterDiscord store: {len(out)} themes")
    return out


class GitHub:
    """Repository search and theme file listing, with a cache of each
    repository's theme files keyed by its last push, so a daily run only
    lists the repositories that changed (Actions' token allows 1000 calls an hour)."""

    def __init__(self, fetcher: Fetcher, cache_path: Path | None) -> None:
        self.fetcher = fetcher
        self.repos: dict[str, dict | None] = {}
        self.cache_path = cache_path
        self.cache: dict[str, dict] = {}
        if cache_path and cache_path.exists():
            try:
                self.cache = json.loads(cache_path.read_text())
            except json.JSONDecodeError:
                self.cache = {}
        self.limited = False
        self.listed = 0
        self.reused = 0

    def save(self) -> None:
        if self.cache_path:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            self.cache_path.write_text(json.dumps(self.cache, separators=(",", ":")))

    def repo(self, name: str) -> dict | None:
        if name not in self.repos:
            self.repos[name] = self.fetcher.json(f"https://api.github.com/repos/{name}", github_api=True)
        return self.repos[name]

    def theme_files(self, name: str, limit: int, plain_css: bool = False) -> list[str]:
        repo = self.repo(name)
        if not repo or repo.get("fork") or repo.get("archived"):
            return []
        cached = self.cache.get(name)
        if cached and cached.get("pushed_at") == repo.get("pushed_at") and "css" in cached:
            self.reused += 1
            paths, plain = cached["paths"], cached["css"]
        elif self.limited:
            # Out of API calls: use what an earlier run saw, the rest waits for tomorrow.
            paths, plain = (cached["paths"], cached.get("css", [])) if cached else ([], [])
        else:
            url = f"https://api.github.com/repos/{name}/git/trees/{urllib.parse.quote(repo['default_branch'])}?recursive=1"
            tree = self.fetcher.json(url, github_api=True)
            if tree is None:
                if self.fetcher.last_status in (403, 429):
                    self.limited = True
                    log("  GitHub API limit reached; uncached repositories wait for the next run")
                return cached["paths"] if cached else []
            self.listed += 1
            blobs = [item["path"] for item in tree.get("tree", []) if item.get("type") == "blob"]
            paths = [p for p in blobs if p.lower().endswith(".theme.css")]
            plain = [p for p in blobs if PLAIN_CSS.search(p) and not PLAIN_CSS_SKIP.search(p)]
            self.cache[name] = {"pushed_at": repo.get("pushed_at"), "paths": paths, "css": plain}
        if not paths and plain_css:
            # Vencord themes are often plain .css files; the build keeps the ones with a theme header.
            return sorted(plain, key=lambda p: (p.count("/"), len(p)))[:3]
        # Phoenix builds first, then the shallowest files, which are the main themes.
        return sorted(paths, key=lambda p: (not NATIVE_HINT.search(p), p.count("/"), len(p)))[:limit]

    def search_repos(self, query: str, limit: int) -> list[str]:
        names: list[str] = []
        for page in range(1, 11):
            url = "https://api.github.com/search/repositories?" + urllib.parse.urlencode(
                {"q": query, "sort": "stars", "per_page": 100, "page": page}
            )
            data = self.fetcher.json(url, github_api=True)
            if data is None and self.fetcher.last_status in (403, 429):
                time.sleep(65)
                self.fetcher.cache.pop(url, None)
                data = self.fetcher.json(url, github_api=True)
            items = (data or {}).get("items", [])
            for item in items:
                # A search result already holds the repository's details.
                self.repos[item["full_name"]] = item
                names.append(item["full_name"])
            if len(items) < 100 or len(names) >= limit:
                break
        return names[:limit]

    def search_code(self, query: str) -> list[tuple[str, str]]:
        # Code search allows a few calls a minute and often refuses Actions'
        # token; the repositories it finds are also listed in sources.json.
        url = "https://api.github.com/search/code?" + urllib.parse.urlencode({"q": query, "per_page": 100})
        data = self.fetcher.json(url, github_api=True)
        if data is None:
            time.sleep(65)
            self.fetcher.cache.pop(url, None)
            data = self.fetcher.json(url, github_api=True)
        data = data or {}
        return [(item["repository"]["full_name"], item["path"]) for item in data.get("items", [])]


def collect_github(fetcher: Fetcher, sources: dict, cache_path: Path | None) -> list[dict]:
    gh = GitHub(fetcher, cache_path)
    excluded = [re.compile(p, re.IGNORECASE) for p in sources.get("exclude_repos", [])]
    excluded_paths = [re.compile(p, re.IGNORECASE) for p in sources.get("exclude_paths", [])]
    wanted: dict[tuple[str, str], None] = {}

    def allowed(repo: str) -> bool:
        return not any(p.search(repo) for p in excluded)

    for repo in sources.get("repos", []):
        for path in gh.theme_files(repo, sources.get("files_per_repo", 150)):
            wanted[(repo, path)] = None

    found: dict[str, None] = {}
    for query in sources.get("repo_searches", []):
        for repo in gh.search_repos(query, sources.get("repos_per_search", 1000)):
            if allowed(repo):
                found[repo] = None
    # Most starred first, so an API limit leaves out the least known repositories.
    for repo in sorted(found, key=lambda r: -((gh.repos.get(r) or {}).get("stargazers_count") or 0)):
        for path in gh.theme_files(repo, sources.get("files_per_found_repo", 10), plain_css=True):
            wanted[(repo, path)] = None

    for query in sources.get("code_searches", []):
        for repo, path in gh.search_code(query):
            if allowed(repo) and path.lower().endswith(".theme.css"):
                wanted[(repo, path)] = None
    gh.save()

    out = []
    for repo_name, path in wanted:
        if any(p.search(path) for p in excluded_paths):
            continue
        repo = gh.repo(repo_name)
        if not repo or repo.get("archived") or repo.get("fork"):
            continue
        out.append(
            {
                "origin": "github",
                "url": github_raw(repo_name, repo["default_branch"], path),
                "page": f"https://github.com/{repo_name}/blob/{repo['default_branch']}/{urllib.parse.quote(path)}",
                "repo": repo_name,
                "path": path,
                "author": repo["owner"]["login"],
                "stars": repo.get("stargazers_count") or 0,
                "license": (repo.get("license") or {}).get("spdx_id"),
            }
        )
    log(
        f"GitHub: {len(found)} repositories found by search, {gh.listed} listed, "
        f"{gh.reused} unchanged since the last run, {len(out)} theme files"
    )
    return out


def source_key(url: str) -> str:
    """Names a file by repository and path, whatever commit or branch a link pins."""
    match = re.match(r"https://raw\.githubusercontent\.com/([^/]+/[^/]+)/[^/]+/(.+)", url)
    if match:
        return f"{match.group(1).lower()}/{urllib.parse.unquote(match.group(2)).lower()}"
    return url


# ---------------------------------------------------------------- evaluation


def evaluate(paths: list[Path]) -> dict[str, dict]:
    results: dict[str, dict] = {}
    for start in range(0, len(paths), 200):
        batch = [str(p) for p in paths[start : start + 200]]
        run = subprocess.run([str(EVALTOOL), *batch], capture_output=True, text=True, check=True)
        for line in run.stdout.splitlines():
            data = json.loads(line)
            results[data["file"]] = data
    return results


def coverage(tokens: dict[str, str]) -> int:
    return sum(1 for name in CORE_TOKENS if name in tokens)


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:60] or "theme"


def header_text(value: str | None) -> str:
    return re.sub(r"\s+", " ", (value or "").replace("*/", "")).strip()


def palette_css(entry: dict, modes: dict[str, dict[str, str]]) -> str:
    """A self-contained .theme.css holding only the colors the theme resolves to."""
    lines = [
        "/**",
        f" * @name {header_text(entry['name'])}",
        f" * @author {header_text(entry['author'])}",
        f" * @description {header_text(entry.get('description')) or 'A Discord theme'}"
        + (" (colors adapted" if entry.get("adapted") else " (colors converted")
        + " for Discord Phoenix by Phoenix Themes)",
        f" * @source {entry['page']}",
        " */",
        "",
    ]
    for mode in ("dark", "light"):
        tokens = modes.get(mode) or {}
        if not tokens:
            continue
        lines.append(f".theme-{mode} {{")
        lines.extend(f"  --{name}: {value};" for name, value in sorted(tokens.items()))
        lines.append("}")
        lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------- main


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(ROOT / "site"), help="the site directory to write into")
    parser.add_argument("--base-url", default="https://naysurgithub.github.io/phoenix-themes/")
    parser.add_argument("--work", help="keep the inlined themes and the list of rejected ones in this directory")
    parser.add_argument("--cache", default=str(ROOT / ".cache/github.json"), help="where to keep the repository file lists between runs")
    args = parser.parse_args()

    if not EVALTOOL.exists():
        sys.exit(f"Build the evaluator first: cargo build --release --manifest-path {EVALTOOL.parents[2]}/Cargo.toml")

    out = Path(args.out)
    base_url = args.base_url.rstrip("/") + "/"
    sources = json.loads(SOURCES.read_text())
    fetcher = Fetcher(os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN"))

    candidates = collect_betterdiscord(fetcher) + collect_github(fetcher, sources, Path(args.cache))
    blocked = {source_key(u) for u in sources.get("exclude_files", [])}
    seen: dict[str, dict] = {}
    for item in candidates:
        key = source_key(item["url"])
        if key in blocked:
            continue
        if key in seen:
            # The store entry and the repository file are one theme: keep both counts.
            seen[key].setdefault("stars", item.get("stars"))
            seen[key].setdefault("downloads", item.get("downloads"))
            continue
        seen[key] = item
    items = list(seen.values())
    log(f"{len(items)} distinct theme files")

    work = Path(args.work) if args.work else Path(tempfile.mkdtemp(prefix="phoenix-themes-"))
    work.mkdir(parents=True, exist_ok=True)
    rejected: list[dict] = []

    def prepare(index_item: tuple[int, dict]) -> tuple[dict, Path] | None:
        index, item = index_item
        raw = fetcher.get(item["url"])
        if raw is None:
            return None
        if not item["url"].lower().endswith(".theme.css") and item["origin"] == "github" and not THEME_HEADER.search(raw[:3000]):
            return None  # a stylesheet, not a theme
        flat, imports = flatten(fetcher, raw, item["url"])
        path = work / f"{index:04d}.css"
        path.write_text(flat)
        item["imports"] = imports
        item["native"] = bool(
            NATIVE_HINT.search(item.get("path", ""))
            or PHOENIX_ONLY.search(flat)
            or (NATIVE_HINT.search(raw[:4000]) and "@import" not in raw)
        )
        item["flat"] = path
        item["background_image"] = bool(IMAGE_VAR.search(flat))
        return item, path

    with ThreadPoolExecutor(max_workers=8) as pool:
        prepared = [p for p in pool.map(prepare, enumerate(items)) if p]
    results = evaluate([path for _, path in prepared])

    entries: list[dict] = []
    ids: set[str] = set()
    palettes = out / "t"
    palettes.mkdir(parents=True, exist_ok=True)
    for stale in palettes.glob("*.theme.css"):
        stale.unlink()

    retry: list[tuple[dict, Path, str, bool, Path, dict]] = []

    def add_entry(
        item: dict,
        path: Path,
        result: dict | None,
        adapted: tuple[str, bool] | None = None,
        original: tuple[Path, dict] | None = None,
    ) -> None:
        if not result or "error" in result:
            return
        modes = result["modes"]
        scores = {mode: coverage(modes.get(mode) or {}) for mode in ("dark", "light")}
        best = max(scores.values())
        if adapted is None and original is None and best < FULL_AT and not item["native"]:
            # Its own color variables may belong to a family we can read.
            found = adapt(modes.get("dark") or modes.get("light") or {})
            if found:
                css, family, generated = found
                adapted_path = path.with_suffix(".adapted.css")
                adapted_path.write_text(path.read_text() + css)
                retry.append((item, adapted_path, family, generated, path, result))
                return
        if adapted is not None and original is not None:
            original_best = max(coverage(m or {}) for m in original[1]["modes"].values())
            if best <= original_best:
                # Adapting didn't add colors: list the theme as it is.
                add_entry(item, original[0], original[1], None, original)
                return
        if best < PARTIAL_AT:
            rejected.append({"file": str(path), "url": item["url"], "score": best})
            return
        name = result.get("name") or item.get("name") or Path(item.get("path", "theme")).name.split(".")[0]
        # A theme's own @author names who made it; a repository can collect other people's themes.
        declared = re.sub(r"\s+", " ", result.get("author") or "").strip()
        if item["origin"] == "github" and declared and len(declared) <= 60:
            author = declared
        else:
            author = item.get("author") or declared or "unknown"
        if item["origin"] == "betterdiscord":
            name = item["name"]
        entry_id = slugify(f"{name}-{author}")
        while entry_id in ids:
            entry_id += "-x"
        ids.add(entry_id)

        entry = {
            "id": entry_id,
            "name": name,
            "author": author,
            "description": item.get("description") or result.get("description"),
            "origin": item["origin"],
            "page": item["page"],
            "native": item["native"],
            "grade": "full" if best >= FULL_AT else "partial",
            "coverage": scores,
            "core": len(CORE_TOKENS),
            "modes": [m for m in ("dark", "light") if scores[m] >= PARTIAL_AT],
            "downloads": item.get("downloads") or 0,
            "stars": item.get("stars") or 0,
            "tags": item.get("tags") or [],
            "license": item.get("license"),
            "imports": item.get("imports", 0),
            "background_image": item["background_image"],
            "shader": result.get("has_shader", False),
            "preview": {
                mode: {k: v for k, v in (modes.get(mode) or {}).items() if k in PREVIEW_TOKENS}
                for mode in ("dark", "light")
            },
        }
        if adapted:
            entry["adapted"] = {"family": adapted[0], "generated_backgrounds": adapted[1]}
        if item["native"] and not item.get("imports") and item["url"].lower().endswith(".theme.css"):
            # Made for Phoenix: link the author's own file so its element rules and updates stay theirs.
            entry["install"] = item["url"]
        else:
            file_name = f"{entry_id}.theme.css"
            if item["native"]:
                # Made for Phoenix but split over @imports, which Sunbird doesn't follow:
                # serve the whole theme in one file, shader and element rules included.
                note = f"/* {header_text(entry['name'])} by {header_text(author)}, from {entry['page']}, with its @imports inlined by Phoenix Themes. */\n"
                (palettes / file_name).write_text(note + item["flat"].read_text())
            else:
                (palettes / file_name).write_text(palette_css(entry, modes))
            entry["install"] = f"{base_url}t/{file_name}"
            entry["download"] = f"t/{file_name}"
        entries.append(entry)

    for item, path in prepared:
        add_entry(item, path, results.get(str(path)))
    adapted_results = evaluate([r[1] for r in retry]) if retry else {}
    for item, path, family, generated, original_path, original_result in retry:
        add_entry(item, path, adapted_results.get(str(path)), (family, generated), (original_path, original_result))
    log(f"adapted {sum(1 for e in entries if e.get('adapted'))} themes from their own color variables")

    # Copies of one theme (re-uploads, the same file in two repositories)
    # resolve to the same colors: keep the most popular.
    def popularity(entry: dict) -> int:
        return entry["downloads"] + entry["stars"] * 400

    unique: dict[str, dict] = {}
    for entry in entries:
        key = json.dumps(entry["preview"], sort_keys=True)
        if entry["native"]:
            # Phoenix themes sharing colors can still differ in shader and layout rules.
            key += entry["name"].lower()
        kept = unique.get(key)
        if kept is None or (entry["native"], popularity(entry)) > (kept["native"], popularity(kept)):
            unique[key] = entry
    for entry in entries:
        if entry not in unique.values() and entry.get("download"):
            (out / entry["download"]).unlink(missing_ok=True)
    entries = list(unique.values())

    entries.sort(key=lambda e: (not e["native"], e["grade"] != "full", -popularity(e)))
    data = {
        "generated": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "sunbird_parser": "sunbird-tools/sunbird@671c04f",
        "checked": len(prepared),
        "themes": entries,
    }
    (work / "rejected.json").write_text(json.dumps(rejected, indent=1))
    (out / "data").mkdir(parents=True, exist_ok=True)
    (out / "data/themes.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    full = sum(e["grade"] == "full" for e in entries)
    native = sum(e["native"] for e in entries)
    log(f"checked {len(prepared)}, listed {len(entries)} ({full} full palettes, {native} made for Phoenix)")


if __name__ == "__main__":
    main()
