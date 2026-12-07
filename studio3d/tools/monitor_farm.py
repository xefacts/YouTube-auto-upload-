"""monitor_farm.py — Compact GitHub Actions render-farm progress & ETA summary."""
from __future__ import annotations

import json
import subprocess
import sys
from collections import Counter


def main():
    run_id = sys.argv[1] if len(sys.argv) > 1 else "47743553464"
    raw = subprocess.check_output(
        ["gh", "api", f"repos/xefacts/YouTube-auto-upload-/actions/runs/{run_id}/jobs?per_page=200"],
        text=True,
    )
    data = json.loads(raw)
    jobs = data["jobs"]
    by_group: dict[str, list] = {}
    for j in jobs:
        g = j["name"].split(" ")[0]
        by_group.setdefault(g, []).append(j)
    for g, js in by_group.items():
        c = Counter(j["conclusion"] or j["status"] for j in js)
        print(f"{g:10s} total={len(js):3d}  {dict(c)}")
    renders = by_group.get("render", [])
    done_times = [j for j in renders if j["status"] == "completed" and j.get("startedAt") and j.get("completedAt")]
    if done_times:
        from datetime import datetime
        durs = [
            (datetime.fromisoformat(j["completedAt"].replace("Z", "+00:00")) - datetime.fromisoformat(j["startedAt"].replace("Z", "+00:00"))).total_seconds()
            for j in done_times
        ]
        avg = sum(durs) / len(durs)
        waves = (len(renders) + 19) // 20
        print(f"Completed render workers: {len(done_times)}/{len(renders)} | avg worker wall time: {avg/60:.2f} min | waves={waves}")
    fails = [j["name"] for j in jobs if j["conclusion"] not in (None, "success", "skipped")]
    if fails:
        print("FAILED JOBS:", fails)


if __name__ == "__main__":
    main()
