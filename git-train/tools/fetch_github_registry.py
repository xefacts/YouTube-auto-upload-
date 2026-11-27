#!/usr/bin/env python3
"""GitHub se best open-source repos ki live registry banata hai.

Har category ke liye GitHub Search API se top repos (stars ke hisaab se)
leta hai — naam, stars, license, size, description, link — aur
`registry/repos.json` + `registry/SOURCES.md` likhta hai.

Token: GH_TOKEN / GITHUB_TOKEN env ho to authenticated (5000 req/hr),
warna unauthenticated. Sirf public repos, koi code download nahi hota —
clone alag se `tools/clone_selected.py` karta hai (license + size check ke baad).

Usage: python git-train/tools/fetch_github_registry.py
"""
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_JSON = ROOT / "registry" / "repos.json"
OUT_MD = ROOT / "registry" / "SOURCES.md"
PER_PAGE = 8

CATEGORIES = {
    "davinci-resolve": "davinci-resolve",
    "blender": "blender addon",
    "capcut": "capcut",
    "premiere-pro": "premiere-pro",
    "ffmpeg": "ffmpeg video",
    "textures": "pbr textures",
    "3d-models": "gltf model",
    "green-screen": "chroma-key",
    "luts-color": "lut color grading",
    "youtube-tools": "youtube automation",
}


def api(url: str) -> dict:
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "git-train-registry",
    })
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310
        return json.loads(resp.read())


def main() -> int:
    registry = {"generated_by": "git-train/tools/fetch_github_registry.py",
                "categories": {}}
    for cat, query in CATEGORIES.items():
        q = urllib.parse.quote(f"{query} stars:>50")
        data = api(f"https://api.github.com/search/repositories?q={q}"
                   f"&sort=stars&order=desc&per_page={PER_PAGE}")
        repos = []
        for r in data.get("items", []):
            lic = (r.get("license") or {}).get("spdx_id")
            repos.append({
                "full_name": r["full_name"],
                "url": r["html_url"],
                "clone_url": r["clone_url"],
                "description": (r.get("description") or "").strip(),
                "stars": r["stargazers_count"],
                "forks": r["forks_count"],
                "license": lic,
                "size_kb": r["size"],
                "language": r.get("language"),
                "topics": r.get("topics", []),
                "updated_at": r["updated_at"],
                # Clone tabhi allowed jab license saaf ho aur size chhota ho
                "clone_candidate": bool(lic and lic != "NOASSERTION"
                                        and r["size"] < 30_000),
            })
        registry["categories"][cat] = repos
        print(f"{cat}: {len(repos)} repos")

    OUT_JSON.write_text(json.dumps(registry, indent=2))

    lines = ["# GitHub Sources Registry (auto-generated — haath se edit na karein)",
             "",
             "`tools/fetch_github_registry.py` chalane se refresh hota hai.",
             "Clone sirf un repos ka karein jinki **license saaf** ho aur size chhota ho",
             "(`clone_candidate: true`). Baki repos sirf seekhne/reference ke liye hain —",
             "unka code ya asset bina license ke reuse na karein.", ""]
    for cat, repos in registry["categories"].items():
        lines += [f"## {cat}", "",
                  "| Repo | ⭐ | License | Size | Kaam |",
                  "| --- | --- | --- | --- | --- |"]
        for r in repos:
            desc = r["description"].replace("|", "/")[:90]
            lines.append(f"| [{r['full_name']}]({r['url']}) | {r['stars']} "
                         f"| {r['license'] or '—'} | {r['size_kb'] // 1024} MB | {desc} |")
        lines.append("")
    OUT_MD.write_text("\n".join(lines))
    total = sum(len(v) for v in registry['categories'].values())
    print(f"\nRegistry ready: {total} repos -> {OUT_JSON.name}, {OUT_MD.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
