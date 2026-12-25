"""Export paired MP4s from replay.py with EmpaAva's own Gaussian exporter.

Run in the Gaussian environment. --check validates paths and WAV format without
loading Torch or using a GPU. All generated data go to a new output directory.
"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
from unittest.mock import patch
import wave

ROOT = Path(__file__).resolve().parents[1]
AUDIO_FILTER = "highpass=f=70,lowpass=f=7600,loudnorm=I=-16:LRA=11:TP=-1.5,aresample=48000"


def command(cmd, ffmpeg, frames):
    """Use ceil(audio duration * 25) frames. Preserve final H.264 B-frames."""
    if not isinstance(cmd, list) or not cmd or cmd[0] != ffmpeg:
        return cmd
    if "-framerate" in cmd:
        return [*cmd[:-1], "-frames:v", str(frames), cmd[-1]]
    if "-shortest" in cmd and "-c:v" in cmd:
        return [value for value in cmd if value != "-shortest"]
    return cmd


def selection(args):
    with (ROOT / "experiments/lip_motion/cases.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if args.all or int(r["no"]) == args.case]
    if len(rows) != (60 if args.all else 1):
        raise ValueError("Expected --case 1501 through 1560, or --all")
    for row in rows:
        if not row["avatar"].isdigit() or not row["clip_id"].replace("_", "").isalnum():
            raise ValueError("Invalid roster")
        pair = args.pairs / row["clip_id"]
        row["cloud"] = args.gp / "media" / row["avatar"] / "point_cloud.ply"
        for path in [row["cloud"], *(pair / m / "flame_motion.npz" for m in ("B0", "G"))]:
            if not path.is_file():
                raise FileNotFoundError(path)
        row["audio"] = pair / "speech.wav"
        with wave.open(str(row["audio"]), "rb") as w:
            if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (24000, 1, 2):
                raise ValueError("Expected 24 kHz mono PCM16")
            row["target"] = (w.getnframes() + 959) // 960
    return rows


def render(args, row, arm, exporter, torch, np):
    dest = args.output / row["clip_id"] / arm
    dest.mkdir(parents=True, exist_ok=False)
    video = dest / "final_video.mp4"
    options = {
        "gaussian_root": args.gp, "point_path": row["cloud"],
        "motion_path": args.pairs / row["clip_id"] / arm / "flame_motion.npz",
        "audio_path": row["audio"], "out_video": video, "frames_dir": dest / "frames",
        "ffmpeg": args.ffmpeg, "render_mode": "gaussian", "sync_mode": "preserve_motion",
        "width": 550, "height": 802, "fps": 25, "audio_filter": AUDIO_FILTER,
    }
    argv = [exporter.__file__] + [arg for k, v in options.items() for arg in ("--" + k, str(v))]
    random.seed(42)
    np.random.seed(42)
    torch.manual_seed(42)
    torch.cuda.manual_seed_all(42)
    original_run = subprocess.run

    def limited(cmd, *a, **kw):
        return original_run(command(cmd, args.ffmpeg, row["target"]), *a, **kw)

    cwd = Path.cwd()
    try:
        os.chdir(args.system)
        with patch.object(sys, "argv", argv), patch.object(subprocess, "run", limited):
            exporter.main()
    finally:
        os.chdir(cwd)
    probe = json.loads(subprocess.check_output([
        args.ffprobe, "-v", "error", "-count_frames", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,nb_read_frames,r_frame_rate", "-of", "json", str(video)
    ]))["streams"][0]
    if (probe["width"], probe["height"], int(probe["nb_read_frames"]), probe["r_frame_rate"]) != (
            550, 802, row["target"], "25/1"):
        raise RuntimeError(f"Unexpected output for {video}: {probe}")
    pcm = subprocess.check_output([args.ffmpeg, "-v", "error", "-i", str(video),
                                   "-map", "0:a:0", "-f", "s16le", "-"])
    if not pcm:
        raise RuntimeError("Missing decoded audio")
    return hashlib.sha256(pcm).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--system", required=True, type=Path)
    p.add_argument("--pairs", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--case", type=int)
    g.add_argument("--all", action="store_true")
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    args.system = args.system.resolve(strict=True)
    args.pairs = args.pairs.resolve(strict=True)
    args.output = args.output.resolve()
    args.gp = args.system / "integrations/gaussian_avatar"
    src = args.system / "src/avatar_system"
    if not (src / "export_gaussian_video.py").is_file():
        raise FileNotFoundError("Missing EmpaAva video exporter")
    rows = selection(args)
    if args.output.exists():
        raise FileExistsError(args.output)
    if args.check:
        print(f"Checked files and WAV format for {len(rows)} pairs. GPU and codecs not tested.")
        return
    args.ffmpeg, args.ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not args.ffmpeg or not args.ffprobe:
        raise FileNotFoundError("Put ffmpeg and ffprobe on PATH in the Gaussian environment")
    sys.path.insert(0, str(src))
    import numpy as np
    import torch
    import export_gaussian_video as exporter
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA required for Gaussian rendering")
    args.output.mkdir(parents=True)
    for r in rows:
        order = ("B0", "G") if r["first"] == "B0" else ("G", "B0")
        audio = [render(args, r, arm, exporter, torch, np) for arm in order]
        if audio[0] != audio[1]:
            raise RuntimeError("Different audio tracks for " + r["clip_id"])
        shutil.copyfile(r["audio"], args.output / r["clip_id"] / "speech.wav")
        print(r["no"], r["target"], "frames each, identical decoded audio")


if __name__ == "__main__":
    main()
