"""validate_builds.py — Build every shot in all 6 timelines headlessly & verify cameras/anchors."""
from __future__ import annotations

import argparse
import json
import time
import traceback
from pathlib import Path

from ..scenes.builder import build_shot
from ..engine import core as C

ROOT = Path(__file__).resolve().parents[2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ep", type=int, default=0)
    args = ap.parse_args()
    ok, fail = 0, 0
    report = []
    for tl_p in sorted((ROOT / "studio3d" / "manifests" / "timelines").glob("ep*_timeline.json")):
        tl = json.loads(tl_p.read_text())
        if args.ep and tl["ep"] != args.ep:
            continue
        for sh in tl["shots"]:
            t0 = time.time()
            sid = sh["scene_id"]
            try:
                scene = build_shot(sid, sh["n_frames"], sh["hud_local"], width=480, height=270, samples=4)
                assert scene.camera is not None, "no camera"
                trk_out = ROOT / "work" / "validate" / f"ep{tl['ep']:02d}_s{sh['idx']:02d}.json"
                C.bake_tracks(trk_out, 1, 1)
                C.bake_tracks(trk_out, sh["n_frames"], sh["n_frames"])
                n_objs = len(C.bpy.data.objects)
                dt = time.time() - t0
                ok += 1
                report.append({"ep": tl["ep"], "idx": sh["idx"], "scene": sid, "objs": n_objs, "build_s": round(dt, 2)})
                print(f"OK  ep{tl['ep']} s{sh['idx']:02d} {sid:24s} objs={n_objs:4d} build={dt:.2f}s", flush=True)
            except Exception as e:
                fail += 1
                print(f"FAIL ep{tl['ep']} s{sh['idx']:02d} {sid}: {e}", flush=True)
                traceback.print_exc()
    (ROOT / "work" / "validate").mkdir(parents=True, exist_ok=True)
    (ROOT / "work" / "validate" / f"report_ep{args.ep}.json").write_text(json.dumps(report, indent=2))
    print(f"SUMMARY: ok={ok} fail={fail}", flush=True)


if __name__ == "__main__":
    main()
