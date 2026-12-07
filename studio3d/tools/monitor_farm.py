"""monitor_farm.py — Compact GitHub Actions render-farm progress & ETA summary."""
from __future__ import annotations

import json
import subprocess
import sys
from collections import Counter


def main():
    run_id = sys.argv[1] if len(sys.argv) > 1 else "47743553464"
    raw = subprocess.check_output(
        ["gh", "api", "--paginate", "--jq", ".jobs[]", f"repos/xefacts/YouTube-auto-upload-/actions/runs/{run_id}/jobs?per_page=100"],
        text=True,
    )
    jobs = [json.loads(line) for line in raw.splitlines() if line.strip()]
    by_group: dict[str, list] = {}
    for j in jobs:
        g = j["name"].split(" ")[0]
        by_group.setdefault(g, []).append(j)
    for g, js in by_group.items():
        c = Counter(j["conclusion"] or j["status"] for j in js)
        print(f"{g:10s} total={len(js):3d}  {dict(c)}")
    renders = by_group.get("render", [])
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    done_times = [j for j in renders if j["status"] == "completed" and j.get("started_at") and j.get("completed_at")]
    if done_times:
        durs = [
            (datetime.fromisoformat(j["completed_at"].replace("Z", "+00:00")) - datetime.fromisoformat(j["started_at"].replace("Z", "+00:00"))).total_seconds()
            for j in done_times
        ]
        recent = durs[-15:]
        avg = sum(recent) / len(recent)
        active = [j for j in renders if j["status"] == "in_progress" and j.get("started_at")]
        queued = [j for j in renders if j["status"] in ("queued", "waiting", "pending")]
        active_rem = [
            max(60.0, avg - (now - datetime.fromisoformat(j["started_at"].replace("Z", "+00:00"))).total_seconds())
            for j in active
        ]
        timeline = sorted(active_rem + [0.0] * max(0, 20 - len(active_rem)))[:20] or [0.0]
        rem_work = [avg] * len(queued)
        for w in rem_work:
            i = min(range(len(timeline)), key=timeline.__getitem__)
            timeline[i] += w
        eta_min = max(timeline) / 60.0 if (active or queued) else 0.0
        eta_ts = (now.timestamp() + max(timeline)) if (active or queued) else now.timestamp()
        print(
            f"Render {len(done_times)}/{len(renders)} done, {len(active)} active, {len(queued)} queued | "
            f"avg(last {len(recent)})={avg/60:.2f} min | render ETA ~{eta_min:.0f} min ({datetime.fromtimestamp(eta_ts, timezone.utc).strftime('%H:%M UTC')})"
        )
    fails = [j["name"] for j in jobs if j["conclusion"] not in (None, "success", "skipped")]
    if fails:
        print("FAILED JOBS:", fails)


if __name__ == "__main__":
    main()
