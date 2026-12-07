"""farm.py — Deterministic load-balanced parallel chunk scheduler (local & GitHub Actions).

Modes:
  python -m studio3d.farm --plan 100                 # build balanced plan for 100 workers
  python -m studio3d.farm --worker 0 --workers 100   # execute worker 0 (idempotent resume)
  python -m studio3d.farm --local --jobs 2           # run 2 local worker processes
  python -m studio3d.farm --blends --ep 1            # export packed .blend files for ep 1
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAN_PATH = ROOT / "studio3d" / "manifests" / "chunk_plan.json"

# Relative render cost per scene family (measured from Cycles QA passes)
COST_HEAVY = {"globe", "satellite", "night_earth", "africa_2africa", "history_1866", "latency_globe", "coast_globe", "tonga_single", "reliance_voyage", "grand_banks", "arpanet_origin", "uk_landing", "globe_redundancy"}
COST_MED = {"ship", "undersea", "continental", "shore_landing", "trawler", "storm", "repair_grapple", "datacenter", "city", "radio", "edge_cache", "repeater_chain", "attenuation", "shark", "congo", "tonga_eruption", "blackout"}


def scene_cost(sid: str) -> float:
    if any(sid.startswith(k) for k in COST_HEAVY):
        return 1.25
    if any(sid.startswith(k) for k in COST_MED):
        return 1.30
    if sid in ("router_sorting", "ixp_hall", "cold_aisle", "server_pullout", "light_detector", "server_response_pcb"):
        return 1.25
    return 1.0


def build_plan(n_workers: int, chunk_size: int = 40) -> dict:
    chunks = []
    for tl_p in sorted((ROOT / "studio3d" / "manifests" / "timelines").glob("ep*_timeline.json")):
        tl = json.loads(tl_p.read_text())
        for sh in tl["shots"]:
            w = scene_cost(sh["scene_id"])
            c0 = 1
            while c0 <= sh["n_frames"]:
                c1 = min(sh["n_frames"], c0 + chunk_size - 1)
                nf = c1 - c0 + 1
                chunks.append(
                    {
                        "id": f"ep{tl['ep']:02d}_s{sh['idx']:02d}_{c0:04d}_{c1:04d}",
                        "ep": tl["ep"],
                        "shot": sh["idx"],
                        "scene_id": sh["scene_id"],
                        "c0": c0,
                        "c1": c1,
                        "n_frames": nf,
                        "weight": round(nf * w, 2),
                    }
                )
                c0 = c1 + 1
    # Greedy longest-processing-time assignment -> near-optimal load balance across workers
    chunks_sorted = sorted(chunks, key=lambda c: -c["weight"])
    buckets = [[] for _ in range(n_workers)]
    loads = [0.0] * n_workers
    for c in chunks_sorted:
        i = min(range(n_workers), key=lambda k: loads[k])
        buckets[i].append(c)
        loads[i] += c["weight"]
    # Sort each worker's queue by (ep, shot, c0) for readable logs & episode locality
    for b in buckets:
        b.sort(key=lambda c: (c["ep"], c["shot"], c["c0"]))
    plan = {
        "chunk_size": chunk_size,
        "n_workers": n_workers,
        "total_chunks": len(chunks),
        "total_frames": sum(c["n_frames"] for c in chunks),
        "total_weight": round(sum(loads), 1),
        "max_worker_weight": round(max(loads), 1),
        "min_worker_weight": round(min(loads), 1),
        "workers": buckets,
    }
    PLAN_PATH.parent.mkdir(parents=True, exist_ok=True)
    PLAN_PATH.write_text(json.dumps(plan, indent=1))
    return plan


def valid_mp4(path: Path, expected_frames: int) -> bool:
    import cv2

    if not path.exists() or path.stat().st_size < 2048:
        return False
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        return False
    nf = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    cap.release()
    return nf == expected_frames and w == 1280


def run_worker(worker: int, n_workers: int | None, out_dir: Path, samples: int = 8, plan: dict | None = None, max_chunks: int = 0) -> dict:
    if plan is None:
        plan = json.loads(PLAN_PATH.read_text())
    if n_workers is None:
        n_workers = plan["n_workers"]
    if n_workers != plan["n_workers"]:
        # Re-balance dynamically if caller overrides worker count
        plan = build_plan(n_workers, plan["chunk_size"])
    queue = plan["workers"][worker]
    if max_chunks > 0:
        queue = queue[:max_chunks]
    t0 = time.time()
    done, skipped = 0, 0
    log_dir = out_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"worker_{worker:03d}.log"
    with log_file.open("a") as lf:
        for c in queue:
            out_mp4 = out_dir / "chunks" / f"{c['id']}.mp4"
            if valid_mp4(out_mp4, c["n_frames"]):
                skipped += 1
                continue
            cmd = [
                sys.executable, "-m", "studio3d.render_shot",
                "--ep", str(c["ep"]), "--shot", str(c["shot"]),
                "--c0", str(c["c0"]), "--c1", str(c["c1"]),
                "--out", str(out_dir), "--samples", str(samples),
            ]
            env = dict(os.environ)
            env["PYTHONPATH"] = str(ROOT) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
            proc = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True)
            if proc.returncode != 0 or not valid_mp4(out_mp4, c["n_frames"]):
                lf.write(f"FAILED {c['id']}\n{proc.stdout[-2000:]}\n{proc.stderr[-4000:]}\n")
                lf.flush()
                raise RuntimeError(f"Worker {worker} failed on {c['id']} — see {log_file}")
            line = [ln for ln in proc.stdout.splitlines() if ln.startswith("CHUNK_DONE")]
            msg = line[-1] if line else f"DONE {c['id']}"
            print(f"[w{worker:03d}] {msg}", flush=True)
            lf.write(msg + "\n")
            lf.flush()
            done += 1
    summary = {"worker": worker, "rendered": done, "skipped": skipped, "elapsed_s": round(time.time() - t0, 1)}
    (out_dir / "logs" / f"worker_{worker:03d}_summary.json").write_text(json.dumps(summary, indent=2))
    return summary


def export_blends_ep(ep: int, out_dir: Path, worker: int = 0, workers: int = 1):
    tl = json.loads((ROOT / "studio3d" / "manifests" / "timelines" / f"ep{ep:02d}_timeline.json").read_text())
    for sh in tl["shots"]:
        if sh["idx"] % workers != worker:
            continue
        out = out_dir / f"ep{ep:02d}_s{sh['idx']:02d}_{sh['scene_id']}.blend"
        if out.exists() and out.stat().st_size > 10000:
            continue
        cmd = [sys.executable, "-m", "studio3d.render_shot", "--ep", str(ep), "--shot", str(sh["idx"]), "--save-blend", str(out_dir)]
        env = dict(os.environ)
        env["PYTHONPATH"] = str(ROOT)
        subprocess.run(cmd, cwd=str(ROOT), env=env, check=True, capture_output=True)
        print(f"BLEND_OK {out.name}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", type=int, default=0, help="generate plan for N workers")
    ap.add_argument("--chunk-size", type=int, default=40)
    ap.add_argument("--worker", type=int, default=None)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--local", action="store_true")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--out", type=Path, default=ROOT / "artifacts" / "render")
    ap.add_argument("--samples", type=int, default=8)
    ap.add_argument("--max-chunks", type=int, default=0)
    ap.add_argument("--blends", action="store_true")
    ap.add_argument("--ep", type=int, default=0)
    args = ap.parse_args()

    if args.plan:
        p = build_plan(args.plan, args.chunk_size)
        print(json.dumps({k: v for k, v in p.items() if k != "workers"}, indent=2))
        return
    if args.blends:
        eps = [args.ep] if args.ep else list(range(1, 7))
        bdir = ROOT / "artifacts" / "blends"
        for ep in eps:
            export_blends_ep(ep, bdir, worker=args.worker or 0, workers=args.workers or 1)
        return
    if args.local:
        plan = json.loads(PLAN_PATH.read_text()) if PLAN_PATH.exists() else build_plan(args.jobs, args.chunk_size)
        if plan["n_workers"] != args.jobs:
            plan = build_plan(args.jobs, args.chunk_size)
        with cf.ThreadPoolExecutor(max_workers=args.jobs) as ex:
            futs = [ex.submit(run_worker, w, args.jobs, args.out, args.samples, plan) for w in range(args.jobs)]
            for f in futs:
                print("WORKER_SUMMARY", f.result(), flush=True)
        return
    if args.worker is not None:
        s = run_worker(args.worker, args.workers, args.out, args.samples, max_chunks=args.max_chunks)
        print("WORKER_SUMMARY " + json.dumps(s), flush=True)
        return
    ap.print_help()


if __name__ == "__main__":
    main()
