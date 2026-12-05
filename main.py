#!/usr/bin/env python3
"""Top-level CLI entrypoint for the YouTube Auto-Upload Pipeline.

Usage:
  python main.py --simulate           # Zero-secret offline E2E simulation with real synthetic MP4s
  python main.py --validate-config    # Offline check of secrets/config shapes & ledger
  python main.py --doctor             # Live preflight check (Drive, Gemini, YouTube, ffmpeg)
  python main.py --dry-run            # Safe live Drive + Gemini inspection without uploading
  python main.py --live               # Production run (upload approved videos + update ledger)
  python main.py --inspect video.mp4  # Run local technical A/V quality check on one video
"""

from __future__ import annotations

import sys

from yt_pipeline.cli import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
