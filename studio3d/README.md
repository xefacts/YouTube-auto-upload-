# Studio3D — Parallel Blender Explainer Pipeline

Recreates the 6-part English **"How the Internet Actually Works"** explainer series in the soft-PBR
cutaway / 3D-tracked-HUD style of the reference videos.

## Pipeline stages
1. **Reference analysis (tracked, restart-safe)** — `studio3d/refs/`
   - Word-level Whisper transcripts (`part*_transcript.json/.txt`), per-frame cut/optical-flow/luma telemetry
     (`part*_telemetry.json`), and 60-frame contact sheets (`part*_sheet_A/B.jpg`).
   - Regenerate from Drive MP4s in `google_drive/`: `python -m studio3d.tools.analyze_refs`
2. **Voice-first timeline + original score/SFX** — `studio3d/audio/produce.py`
   - Script: `studio3d/scripts/series.py` (81 shots across 6 episodes).
   - Piper `en_US-lessac-medium` narration sets exact 30 fps frame counts; HUD timings scale proportionally.
   - Original numpy-synthesized ambient pad + whoosh/laser/rumble foley, sidechain-ducked and mastered to `-14 LUFS`.
   - Emits tracked timelines (`manifests/timelines/`), AAC masters (`manifests/audio/`), and subtitles (`manifests/subtitles/`).
3. **Procedural 3D kits & shot builder** — `engine/core.py`, `kits/tech.py`, `kits/subsea.py`, `scenes/builder.py`
   - Cycles CPU tuned for speed: 854×480 3D render → Lanczos upscale + native 1280×720 HUD (`engine/hud.py`).
   - `emission_sampling="NONE"` on decorative glows/screens, pre-baked Earth+clouds map, batched SMD/city/rack meshes,
     `use_persistent_data=True`, adaptive sampling + OpenImageDenoise FAST.
   - Continuous gliding cameras + zero-shutter mid-shot punch cuts on long close-ups.
4. **Parallel render farm** — `farm.py`, `render_shot.py`, `assemble_episode.py`
   - Deterministic greedy load-balanced chunking (default 40-frame chunks across 120 workers).
   - Stateless subprocess per chunk (full memory reclamation), idempotent resume via OpenCV frame-count checks.
   - GitHub Actions workflow: `.github/workflows/render_farm.yml` (`plan` → 120 render jobs + 6 `.blend` export jobs → `assemble`).

## Local commands
```bash
bash studio3d/bootstrap_local.sh && source work/env.sh
python -m studio3d.audio.produce --ep 0                 # TTS + score + timelines + AAC + SRT
python -m studio3d.tools.validate_builds                # dry-build all 81 shots
python -m studio3d.tools.qa_grid --eps 1,2,3,4,5,6      # 1-frame HUD QA grid per shot
python -m studio3d.farm --plan 2 --chunk-size 40
python -m studio3d.farm --local --jobs 2 --samples 8    # local 2-worker render
python -m studio3d.farm --blends                        # export packed .blend projects
python -m studio3d.assemble_episode --ep 0              # stitch + mux + QA + metadata
python -m studio3d.tools.package_metadata --dir artifacts/final   # QA gate + >=3 YouTube chapters + upload guide
python -m studio3d.deliver --dir artifacts/final        # resumable Drive upload + GitHub Release
```

## Cloud runs & delivery
New workflows on a non-default branch cannot be invoked via `gh workflow run` until merged into `main`,
so branch-scoped path triggers are used (leaving `main` untouched):
- `studio3d/triggers/smoke.json` / `full.json` → `Studio3D Parallel Render Farm` (smoke vs full auto-detected from changed trigger file).
- `studio3d/triggers/blends.json` → `Studio3D Export Blend Projects` (6 packed `.blend` ZIPs → Drive + release `studio3d-blends-v1`).
- `studio3d/triggers/publish.json` (`{"run_id": <farm_run_id>}`) → `Studio3D Publish Final Videos`
  (downloads `final-episodes` inside Actions, runs `package_metadata` QA gate, uploads to Drive folder
  `1E0aAb4vPbqtkgpOeRuWsq9zZmZaqxjdE` + release `studio3d-v1`). Zero re-rendering.

Monitor any run:
```bash
python studio3d/tools/monitor_farm.py <run_id>
```
