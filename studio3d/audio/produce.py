"""produce.py — Voice-first timeline builder, original score + SFX mixer, SRT/chapters.

Pipeline:
  script -> Piper TTS per shot -> exact frame counts -> HUD frame timings ->
  synthesized ambient underscore + foley ducked under narration -> -14 LUFS master.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import os
import subprocess
import wave
from pathlib import Path

import numpy as np

from ..engine.hud import get_ffmpeg_exe
from ..scripts.series import EPISODES

ROOT = Path(__file__).resolve().parents[2]
MODELS = Path(os.environ.get("STUDIO3D_MODELS", ROOT / "artifacts" / "models"))
PIPER_ONNX = MODELS / "piper" / "en_US-lessac-medium.onnx"
OUT_AUDIO = ROOT / "artifacts" / "audio"
OUT_TIMELINES = ROOT / "studio3d" / "manifests" / "timelines"

FPS = 30
PRE_ROLL_S = 0.18
POST_ROLL_S = 0.24


def read_wav(path_or_buf) -> tuple[np.ndarray, int]:
    with wave.open(str(path_or_buf) if isinstance(path_or_buf, (str, Path)) else path_or_buf, "rb") as wf:
        sr = wf.getframerate()
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())
    if sw == 2:
        a = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sw == 4:
        a = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        raise ValueError(f"Unsupported wav width {sw}")
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    return a, sr


def write_wav(path: Path, data: np.ndarray, sr: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = np.clip(data, -1.0, 1.0)
    if data.ndim == 1:
        ch = 1
    else:
        ch = data.shape[1]
    pcm = (data * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(ch)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def resample(a: np.ndarray, sr_from: int, sr_to: int) -> np.ndarray:
    if sr_from == sr_to or len(a) == 0:
        return a
    n = int(round(len(a) * sr_to / sr_from))
    x_old = np.linspace(0.0, 1.0, num=len(a), endpoint=False)
    x_new = np.linspace(0.0, 1.0, num=n, endpoint=False)
    return np.interp(x_new, x_old, a).astype(np.float32)


def trim_silence(a: np.ndarray, sr: int, thresh_db: float = -48.0) -> np.ndarray:
    if len(a) == 0:
        return a
    win = max(1, int(sr * 0.01))
    env = np.sqrt(np.convolve(a * a, np.ones(win) / win, mode="same") + 1e-12)
    db = 20.0 * np.log10(env + 1e-9)
    idx = np.where(db > thresh_db)[0]
    if len(idx) == 0:
        return a
    pad = int(sr * 0.03)
    return a[max(0, idx[0] - pad) : min(len(a), idx[-1] + pad)]


def match_rms(a: np.ndarray, target_db: float = -18.5) -> np.ndarray:
    rms = float(np.sqrt(np.mean(a * a) + 1e-12))
    gain = (10.0 ** (target_db / 20.0)) / max(rms, 1e-6)
    return np.tanh(a * gain * 1.05) * 0.92


# ---------------------------------------------------------------------------
# Original score & SFX (pure numpy DSP — 100% copyright-safe)
# ---------------------------------------------------------------------------
def synth_pad(total_s: float, sr: int, seed: int = 1) -> np.ndarray:
    n = int(total_s * sr)
    t = np.arange(n, dtype=np.float32) / sr
    out = np.zeros(n, dtype=np.float32)
    # Slow evolving chord progression in D major / B minor (warm documentary bed)
    chords = [
        [146.83, 220.00, 293.66, 369.99],  # Dmaj7-ish
        [123.47, 185.00, 246.94, 293.66],  # Bm
        [98.00, 146.83, 196.00, 246.94],   # Gmaj
        [110.00, 164.81, 220.00, 277.18],  # A sus
    ]
    seg = 8.0
    rng = np.random.default_rng(seed)
    phases = rng.uniform(0, 2 * np.pi, size=8)
    for ci in range(int(math.ceil(total_s / seg)) + 1):
        t0, t1 = ci * seg, min(total_s, (ci + 1) * seg + 1.5)
        i0, i1 = int(t0 * sr), min(n, int(t1 * sr))
        if i0 >= i1:
            break
        lt = t[i0:i1] - t0
        # raised-cosine crossfade window over segment
        w = np.ones_like(lt)
        fade = 1.2
        w *= np.clip(lt / fade, 0, 1) * np.clip((t1 - t0 - lt) / fade, 0, 1)
        chord = chords[ci % len(chords)]
        tone = np.zeros_like(lt)
        for k, f in enumerate(chord):
            det = 1.0 + (0.0015 if k % 2 else -0.0015)
            tone += 0.25 * np.sin(2 * np.pi * f * lt + phases[k % 8])
            tone += 0.12 * np.sin(2 * np.pi * f * det * lt + phases[(k + 3) % 8])
            tone += 0.05 * np.sin(2 * np.pi * f * 2.0 * lt)
        # gentle 96 BPM pulse gate on upper harmonics
        pulse = 0.72 + 0.28 * (0.5 + 0.5 * np.sin(2 * np.pi * (96 / 60.0) * lt)) ** 4
        out[i0:i1] += tone * w * pulse * 0.22
    return out


def synth_whoosh(sr: int, dur: float = 0.45, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(dur * sr)
    noise = rng.standard_normal(n).astype(np.float32)
    # simple one-pole band-swept smoothing
    env = np.clip(np.sin(np.linspace(0, np.pi, n, dtype=np.float32)), 0.0, 1.0) ** 2.2
    kernel = np.ones(18, dtype=np.float32) / 18.0
    smooth = np.convolve(noise, kernel, mode="same")
    return smooth * env * 0.35


def synth_blip(sr: int, freq: float = 1180.0, dur: float = 0.16) -> np.ndarray:
    t = np.arange(int(dur * sr), dtype=np.float32) / sr
    env = np.exp(-t * 22.0)
    return (np.sin(2 * np.pi * freq * t) + 0.3 * np.sin(2 * np.pi * freq * 2 * t)) * env * 0.22


def synth_rumble(sr: int, dur: float) -> np.ndarray:
    rng = np.random.default_rng(77)
    n = int(dur * sr)
    noise = rng.standard_normal(n).astype(np.float32)
    kernel = np.ones(400, dtype=np.float32) / 400.0
    low = np.convolve(noise, kernel, mode="same")
    env = np.minimum(1.0, np.arange(n) / (sr * 1.2)) * np.minimum(1.0, (n - np.arange(n)) / (sr * 1.5))
    return low * env * 1.8


RUMBLE_SCENES = {
    "ship_cutaway_cost", "undersea_plow", "continental_drop", "abyss_hose_teaser",
    "attenuation_37mi", "repeater_chain", "reliance_ship", "ship_tension_control",
    "storm_anchor_2002", "congo_turbidity", "repair_grapple", "rov_reburial",
    "tonga_eruption", "blackout_7min", "underwater_avalanche", "buried_72ft", "shattered_cable",
}
BLIP_SCENES = {
    "desk_tap_link", "pcb_packets", "pcb_envelope", "pcb_sequence", "dns_directory",
    "underground_laser", "router_sorting", "https_handshake", "encrypted_trace",
    "fiber_tir", "fiber_speed", "wdm_streams", "repeater_teardown", "light_detector",
    "server_response_pcb", "arpanet_lo",
}


def fmt_srt_time(s: float) -> str:
    ms = int(round(s * 1000))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    sec, msec = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{sec:02d},{msec:03d}"


def produce_episode(ep_cfg: dict, voice) -> dict:
    ep = ep_cfg["ep"]
    OUT_AUDIO.mkdir(parents=True, exist_ok=True)
    OUT_TIMELINES.mkdir(parents=True, exist_ok=True)
    SR = 44100
    voice_segments = []
    shot_entries = []
    global_frame = 1
    cursor_s = 0.0
    srt_items = []

    for idx, (scene_id, narration, hud_spec) in enumerate(ep_cfg["shots"]):
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            voice.synthesize_wav(narration, wf)
        buf.seek(0)
        a, vsr = read_wav(buf)
        a = trim_silence(a, vsr)
        a = match_rms(a, -18.5)
        a = resample(a, vsr, SR)
        dur_s = len(a) / SR
        shot_s = PRE_ROLL_S + dur_s + POST_ROLL_S
        n_frames = max(int(FPS * 2.0), int(math.ceil(shot_s * FPS)))
        exact_s = n_frames / FPS

        hud_local = []
        hud_global = []
        for h in hud_spec:
            u0, u1 = h.get("u", [0.1, 0.95])
            lf0 = round(u0 * n_frames, 2)
            lf1 = round(u1 * n_frames, 2)
            d_local = {k: v for k, v in h.items() if k != "u"}
            d_local["start"] = lf0 + 1
            d_local["end"] = lf1
            hud_local.append(d_local)
            d_glob = dict(d_local)
            d_glob["start"] = lf0 + global_frame
            d_glob["end"] = lf1 + global_frame - 1
            hud_global.append(d_glob)

        shot_entries.append(
            {
                "idx": idx,
                "scene_id": scene_id,
                "narration": narration,
                "start_frame": global_frame,
                "end_frame": global_frame + n_frames - 1,
                "n_frames": n_frames,
                "duration_s": round(exact_s, 4),
                "voice_offset_s": round(PRE_ROLL_S, 4),
                "voice_dur_s": round(dur_s, 4),
                "hud_local": hud_local,
            }
        )
        voice_segments.append((cursor_s + PRE_ROLL_S, a))
        # Split narration into ~6-word SRT phrases timed proportionally across voice duration
        words = narration.split()
        chunk = 7
        for wi in range(0, len(words), chunk):
            part = words[wi : wi + chunk]
            p0 = cursor_s + PRE_ROLL_S + dur_s * (wi / len(words))
            p1 = cursor_s + PRE_ROLL_S + dur_s * (min(len(words), wi + chunk) / len(words))
            srt_items.append((p0, p1, " ".join(part)))

        cursor_s += exact_s
        global_frame += n_frames

    total_s = (global_frame - 1) / FPS
    total_n = int(round(total_s * SR))
    vtrack = np.zeros(total_n, dtype=np.float32)
    for t0, a in voice_segments:
        i0 = int(round(t0 * SR))
        i1 = min(total_n, i0 + len(a))
        vtrack[i0:i1] += a[: i1 - i0]

    # Score + foley
    music = synth_pad(total_s, SR, seed=ep)
    sfx = np.zeros(total_n, dtype=np.float32)
    for sh in shot_entries:
        cut_t = (sh["start_frame"] - 1) / FPS
        if sh["idx"] > 0:
            w = synth_whoosh(SR, 0.40, seed=ep * 100 + sh["idx"])
            i0 = max(0, int((cut_t - 0.16) * SR))
            i1 = min(total_n, i0 + len(w))
            sfx[i0:i1] += w[: i1 - i0] * 0.45
        if sh["scene_id"] in BLIP_SCENES:
            b = synth_blip(SR, 980 + (sh["idx"] % 4) * 140)
            i0 = int((cut_t + PRE_ROLL_S + 0.15) * SR)
            i1 = min(total_n, i0 + len(b))
            sfx[i0:i1] += b[: i1 - i0]
        if sh["scene_id"] in RUMBLE_SCENES:
            r = synth_rumble(SR, sh["duration_s"])
            i0 = int(cut_t * SR)
            i1 = min(total_n, i0 + len(r))
            sfx[i0:i1] += r[: i1 - i0] * 0.55

    # Smooth voice activity envelope for sidechain ducking (music ~ -18 dB below voice)
    win = int(SR * 0.08)
    venv = np.sqrt(np.convolve(vtrack * vtrack, np.ones(win) / win, mode="same") + 1e-12)
    target = np.where(venv > 0.008, 0.24, 0.55)
    alpha_up = 1.0 - math.exp(-1.0 / (SR * 0.04))
    alpha_dn = 1.0 - math.exp(-1.0 / (SR * 0.35))
    duck = np.empty_like(target)
    cur = 0.55
    for i in range(len(target)):
        cur += (target[i] - cur) * (alpha_up if target[i] < cur else alpha_dn)
        duck[i] = cur
    bed = music * duck + sfx * (0.55 + 0.45 * duck)
    # subtle stereo width on bed (haas 9ms delay)
    delay = int(SR * 0.009)
    bed_r = np.concatenate([np.zeros(delay, dtype=np.float32), bed[:-delay]]) * 0.96 + bed * 0.04
    mix_l = vtrack + bed
    mix_r = vtrack + bed_r
    stereo = np.stack([mix_l, mix_r], axis=1)

    raw_mix = OUT_AUDIO / f"ep{ep:02d}_raw.wav"
    final_mix = OUT_AUDIO / f"ep{ep:02d}_master.wav"
    voice_only = OUT_AUDIO / f"ep{ep:02d}_voice.wav"
    write_wav(raw_mix, stereo, SR)
    write_wav(voice_only, vtrack, SR)
    subprocess.run(
        [
            get_ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(raw_mix),
            "-af", "loudnorm=I=-14:TP=-1.0:LRA=9,aresample=48000",
            "-ar", "48000", "-ac", "2", str(final_mix),
        ],
        check=True,
    )

    srt_path = OUT_AUDIO / f"ep{ep:02d}.srt"
    with srt_path.open("w", encoding="utf-8") as f:
        for i, (p0, p1, txt) in enumerate(srt_items, 1):
            f.write(f"{i}\n{fmt_srt_time(p0)} --> {fmt_srt_time(p1)}\n{txt}\n\n")

    sub_dir = ROOT / "studio3d" / "manifests" / "subtitles"
    sub_dir.mkdir(parents=True, exist_ok=True)
    tracked_srt = sub_dir / f"ep{ep:02d}.srt"
    tracked_srt.write_text(srt_path.read_text(encoding="utf-8"), encoding="utf-8")

    aac_dir = ROOT / "studio3d" / "manifests" / "audio"
    aac_dir.mkdir(parents=True, exist_ok=True)
    aac_master = aac_dir / f"ep{ep:02d}_master.m4a"
    subprocess.run(
        [get_ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", "-i", str(final_mix), "-c:a", "aac", "-b:a", "192k", str(aac_master)],
        check=True,
    )

    timeline = {
        "ep": ep,
        "slug": ep_cfg["slug"],
        "title": ep_cfg["title"],
        "chapter": ep_cfg["chapter"],
        "fps": FPS,
        "render_width": 854,
        "render_height": 480,
        "output_width": 1280,
        "output_height": 720,
        "total_frames": global_frame - 1,
        "duration_s": round((global_frame - 1) / FPS, 3),
        "audio_master": str(final_mix.relative_to(ROOT)),
        "audio_master_aac": str(aac_master.relative_to(ROOT)),
        "srt": str(srt_path.relative_to(ROOT)),
        "shots": shot_entries,
    }
    tl_path = OUT_TIMELINES / f"ep{ep:02d}_timeline.json"
    tl_path.write_text(json.dumps(timeline, indent=2))
    return timeline


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ep", type=int, default=0, help="0 = all episodes")
    args = ap.parse_args()
    from piper import PiperVoice

    voice = PiperVoice.load(str(PIPER_ONNX))
    for ep_cfg in EPISODES:
        if args.ep and ep_cfg["ep"] != args.ep:
            continue
        tl = produce_episode(ep_cfg, voice)
        print(
            f"EP{tl['ep']:02d}: {len(tl['shots'])} shots | {tl['duration_s']:.1f}s | "
            f"{tl['total_frames']} frames | mean shot {tl['duration_s']/len(tl['shots']):.2f}s",
            flush=True,
        )


if __name__ == "__main__":
    main()
