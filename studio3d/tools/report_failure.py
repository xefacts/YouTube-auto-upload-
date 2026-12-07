"""report_failure.py — Post last lines of publish logs to a commit comment (readable from restricted sandboxes)."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path


def main() -> None:
    parts = [f"Studio3D publish run `{os.environ.get('GITHUB_RUN_ID')}` failed. Last log lines:"]
    for name in ("assemble.log", "package.log", "deliver.log"):
        p = Path(name)
        if p.exists():
            tail = "\n".join(p.read_text(errors="replace").splitlines()[-45:])
            parts.append(f"### {name}\n```\n{tail}\n```")
    body = "\n\n".join(parts)[:60000]
    repo = os.environ["GITHUB_REPOSITORY"]
    sha = os.environ["GITHUB_SHA"]
    subprocess.run(["gh", "api", f"repos/{repo}/commits/{sha}/comments", "-f", f"body={body}"], check=False)


if __name__ == "__main__":
    main()
