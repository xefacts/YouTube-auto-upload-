#!/usr/bin/env python3
"""Quality gate: har asset ko rules ke khilaf check karta hai.

Usage:  python media-assets/tools/check_quality.py [--quiet]
Exit code 0 = sab pass, 1 = koi asset fail (CI isi par rukta hai).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from media_lib import iter_assets, probe, grade, validate, category_of  # noqa: E402


def main() -> int:
    quiet = "--quiet" in sys.argv
    assets = iter_assets()
    if not assets:
        print("No assets found.")
        return 0
    failed = 0
    for path in assets:
        problems = validate(path)
        info = probe(path)
        size_mb = path.stat().st_size / 1e6
        rel = path.relative_to(Path(__file__).resolve().parent.parent)
        if problems:
            failed += 1
            print(f"FAIL  {rel}  [{category_of(path)}] {size_mb:.2f} MB")
            for p in problems:
                print(f"        - {p}")
        elif not quiet:
            dims = f"{info.get('width', '?')}x{info.get('height', '?')}"
            extra = f" {info['fps']}fps {info.get('duration_s', '')}s" if "fps" in info else ""
            print(f"PASS  {rel}  [{grade(info)}] {dims}{extra}  {size_mb:.2f} MB")
    print(f"\n{len(assets) - failed}/{len(assets)} assets passed the HQ quality gate.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
