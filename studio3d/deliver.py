"""deliver.py — Deliver rendered episodes / .blend archives to Google Drive & GitHub Releases.

Runs inside GitHub Actions (which has unrestricted egress to Google & GitHub, unlike the
sandbox whose egress allowlist blocks Azure blob storage used by Actions artifact downloads).

Priority:
  1. Google Drive resumable upload into target folder (default: 3d explainervedios)
     trying OAuth user credentials first (owns personal folders), then Service Account,
     then the repo's configured GOOGLE_DRIVE_FOLDER_ID as fallback.
  2. GitHub Release on the working branch (browser-downloadable from anywhere).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

TARGET_DRIVE_FOLDER = "1E0aAb4vPbqtkgpOeRuWsq9zZmZaqxjdE"

MIME_MAP = {
    ".mp4": "video/mp4",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".json": "application/json",
    ".srt": "text/plain",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".zip": "application/zip",
    ".blend": "application/octet-stream",
}


def _candidate_drive_services():
    from googleapiclient.discovery import build
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials as UserCredentials
    from google.oauth2 import service_account
    from yt_pipeline.security import extract_oauth_fields, parse_json_secret

    candidates = []
    # 1) User OAuth refresh token (if it carries Drive scope)
    raw_oauth = os.environ.get("YOUTUBE_OAUTH_JSON", "").strip()
    oauth_payload = None
    if raw_oauth:
        try:
            oauth_payload = parse_json_secret(raw_oauth, "YOUTUBE_OAUTH_JSON")
        except Exception as e:
            print(f"[deliver] OAuth JSON parse skipped: {type(e).__name__}")
    fields = extract_oauth_fields(
        oauth_payload,
        client_id_override=os.environ.get("YOUTUBE_CLIENT_ID", "").strip(),
        client_secret_override=os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip(),
        refresh_token_override=os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip(),
    )
    if fields.get("refresh_token") and fields.get("client_id") and fields.get("client_secret"):
        try:
            creds = UserCredentials(
                token=fields.get("token"),
                refresh_token=fields["refresh_token"],
                token_uri=fields.get("token_uri") or "https://oauth2.googleapis.com/token",
                client_id=fields["client_id"],
                client_secret=fields["client_secret"],
            )
            creds.refresh(Request())
            candidates.append(("oauth_user", build("drive", "v3", credentials=creds, cache_discovery=False)))
        except Exception as e:
            print(f"[deliver] OAuth refresh failed: {str(e)[:160]}")

    # 2) Service Account JSON
    raw_sa = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
    if raw_sa:
        try:
            payload = parse_json_secret(raw_sa, "GOOGLE_SERVICE_ACCOUNT_JSON")
            sa_creds = service_account.Credentials.from_service_account_info(
                payload, scopes=["https://www.googleapis.com/auth/drive"]
            )
            sa_creds.refresh(Request())
            candidates.append(("service_account", build("drive", "v3", credentials=sa_creds, cache_discovery=False)))
        except Exception as e:
            print(f"[deliver] Service account auth failed: {str(e)[:160]}")
    return candidates


def upload_to_drive(files: list[Path], target_folder: str = TARGET_DRIVE_FOLDER) -> dict | None:
    candidates = _candidate_drive_services()
    if not candidates:
        print("[deliver] No usable Google credentials in environment.")
        return None

    folders_to_try = [target_folder]
    alt = os.environ.get("GOOGLE_DRIVE_FOLDER_ID", "").strip()
    if alt and alt not in folders_to_try:
        folders_to_try.append(alt)

    chosen = None
    for label, svc in candidates:
        for fid in folders_to_try:
            try:
                meta = svc.files().get(
                    fileId=fid, fields="id, name, capabilities(canAddChildren)", supportsAllDrives=True
                ).execute()
                if meta.get("capabilities", {}).get("canAddChildren", True):
                    chosen = (label, svc, fid, meta.get("name", fid))
                    break
                print(f"[deliver] {label} can see folder {meta.get('name')} but cannot add children.")
            except Exception as e:
                print(f"[deliver] {label} cannot write folder {fid[:8]}...: {str(e)[:140]}")
        if chosen:
            break
    if not chosen:
        # Last resort: Service Account root Drive (owned by SA, link still downloadable if shared)
        for label, svc in candidates:
            if label == "service_account":
                chosen = (label, svc, "root", "Service Account My Drive")
                break
    if not chosen:
        return None

    label, svc, fid, fname = chosen
    print(f"[deliver] Uploading {len(files)} files via {label} -> folder '{fname}' ({fid})", flush=True)
    from googleapiclient.http import MediaFileUpload

    uploaded = []
    for p in files:
        mime = MIME_MAP.get(p.suffix.lower(), "application/octet-stream")
        body = {"name": p.name}
        if fid != "root":
            body["parents"] = [fid]
        media = MediaFileUpload(str(p), mimetype=mime, resumable=True, chunksize=8 * 1024 * 1024)
        req = svc.files().create(body=body, media_body=media, fields="id, name, size, webViewLink", supportsAllDrives=True)
        resp = None
        while resp is None:
            _, resp = req.next_chunk()
        # Make viewer-accessible via link so user can open even if uploaded by a service account
        try:
            svc.permissions().create(
                fileId=resp["id"], body={"type": "anyone", "role": "reader"}, supportsAllDrives=True
            ).execute()
        except Exception:
            pass
        link = resp.get("webViewLink") or f"https://drive.google.com/file/d/{resp['id']}/view"
        uploaded.append({"name": resp["name"], "id": resp["id"], "size": int(resp.get("size", 0)), "link": link})
        print(f"[deliver] DRIVE_OK {resp['name']} -> {link}", flush=True)
    return {"auth": label, "folder_id": fid, "folder_name": fname, "files": uploaded}


def create_github_release(tag: str, title: str, notes: str, files: list[Path]) -> str | None:
    branch = os.environ.get("GITHUB_REF_NAME", "arena/f9337097-youtube-auto-upload")
    env = dict(os.environ)
    if "GH_TOKEN" not in env and env.get("GITHUB_TOKEN"):
        env["GH_TOKEN"] = env["GITHUB_TOKEN"]
    existing = subprocess.run(["gh", "release", "view", tag], env=env, capture_output=True, text=True)
    if existing.returncode == 0:
        cmd = ["gh", "release", "upload", tag, *[str(f) for f in files], "--clobber"]
    else:
        cmd = [
            "gh", "release", "create", tag, "--target", branch,
            "--title", title, "--notes", notes, *[str(f) for f in files],
        ]
    proc = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if proc.returncode != 0:
        print(f"[deliver] Release failed: {proc.stderr[-500:]}", flush=True)
        return None
    url = (proc.stdout.strip().splitlines() or [""])[-1]
    if not url.startswith("http"):
        view = subprocess.run(["gh", "release", "view", tag, "--json", "url", "--jq", ".url"], env=env, capture_output=True, text=True)
        url = view.stdout.strip()
    print(f"[deliver] RELEASE_OK {url}", flush=True)
    return url


def write_step_summary(payload: dict) -> None:
    sp = os.environ.get("GITHUB_STEP_SUMMARY")
    lines = ["## Studio3D Delivery Report", ""]
    if payload.get("release_url"):
        lines += [f"**GitHub Release:** {payload['release_url']}", ""]
    drv = payload.get("drive")
    if drv:
        lines += [f"**Google Drive:** folder `{drv['folder_name']}` via `{drv['auth']}`", "", "| File | Size (MB) | Link |", "|---|---|---|"]
        for f in drv["files"]:
            lines.append(f"| {f['name']} | {f['size']/1e6:.2f} | [Open in Drive]({f['link']}) |")
    else:
        lines += ["Google Drive upload was not available with the configured secrets; download from the GitHub Release above."]
    text = "\n".join(lines) + "\n"
    if sp:
        Path(sp).write_text(text)
    print(text, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", type=Path, required=True)
    ap.add_argument("--pattern", type=str, default="*")
    ap.add_argument("--tag", type=str, default="studio3d-v1")
    ap.add_argument("--title", type=str, default="Studio3D — How the Internet Actually Works (6-Part 3D Series)")
    ap.add_argument("--skip-release", action="store_true")
    ap.add_argument("--skip-drive", action="store_true")
    args = ap.parse_args()
    files = sorted(p for p in args.dir.glob(args.pattern) if p.is_file())
    if not files:
        raise SystemExit(f"No files matched {args.pattern} in {args.dir}")
    payload = {"tag": args.tag, "count": len(files)}
    drv = None
    if not args.skip_drive:
        try:
            drv = upload_to_drive(files)
        except Exception as e:
            print(f"[deliver] Drive upload error: {e}", flush=True)
    payload["drive"] = drv
    if not args.skip_release:
        notes = "Procedurally built Blender 4.5 Cycles 3D explainer series (1280x720 @ 30fps, English narration, original score, 3D-tracked HUD)."
        payload["release_url"] = create_github_release(args.tag, args.title, notes, files)
    write_step_summary(payload)
    (args.dir / f"delivery_{args.tag}.json").write_text(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
