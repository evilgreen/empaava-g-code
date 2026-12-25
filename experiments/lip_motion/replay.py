"""Re-run G on a requested experimental pair or all 60. No network or GPU."""

import argparse
import csv
import hashlib
import json
import os
import shutil
import tempfile
import wave
from pathlib import Path

import numpy as np

from empaava_g import correct_motion
from empaava_g.audio import prepare_wav

HERE = Path(__file__).resolve().parent
TOL = 2e-6
SPEAKERS = {"306": "6224", "2001": "1801", "2002": "3553", "2003": "6346"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def catalog():
    with (HERE / "cases.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    expected = [(item, role) for item in range(1, 31)
                for role in (["306"] if item <= 20 else SPEAKERS)]
    require(len(rows) == len(expected) == 60, "Incomplete case list")
    for i, (r, (item, avatar)) in enumerate(zip(rows, expected), 1501):
        speaker = SPEAKERS[avatar]
        require((r["no"], r["item"], r["avatar"], r["speaker"], r["clip_id"]) ==
                (str(i), str(item), avatar, speaker, f"dia{90000 + i}utt1_{speaker}"),
                f"Invalid row {i} in cases.csv")
    return rows


def load_motion(path):
    with np.load(path, allow_pickle=False) as z:
        return dict(z)


def compare(a, b, *, adjusted=False):
    """Allow tolerance for the two adjusted arrays only, never for other fields."""
    require(a.keys() == b.keys(), "Motion keys differ")
    peak = 0.0
    for name, v in a.items():
        w = b[name]
        require(v.dtype == w.dtype and v.shape == w.shape, f"Mismatch in {name}")
        if adjusted and name in ("expr", "jaw_pose"):
            delta = float(np.max(np.abs(v - w)))
            require(delta <= TOL, f"{name} differs from archived G by {delta}")
            peak = max(peak, delta)
        else:
            require(np.array_equal(v, w), f"Changed {name}")
    return peak


def validate_scope(raw, result):
    # Match G to the input outside the 50 expression and 3 jaw components.
    require(raw.keys() == result.keys(), "Unexpected motion fields")
    for key, a in raw.items():
        b = result[key]
        require(a.shape == b.shape and a.dtype == b.dtype, f"Changed {key} layout")
        if key in ("expr", "jaw_pose"):
            require(np.isfinite(b).all(), f"Non-finite {key}")
        if key == "expr":
            require(np.array_equal(a[:, 50:], b[:, 50:]), "Changed expression tail")
        elif key != "jaw_pose":
            require(np.array_equal(a, b), f"Changed {key}")


def verify_archive(exp, run, row, source, raw, result):
    """Verify the stored controls and independently redo the 16 -> 24 kHz conversion."""
    clip = row["clip_id"]
    with tempfile.TemporaryDirectory() as td:
        rebuilt = prepare_wav(exp / "voices" / (clip + ".wav"), Path(td) / "audio.wav")
        require(digest(rebuilt) == row["wav_sha256"], "Resampled voice hash mismatch")
    dt = np.load(run / "raw/deeptalk.npy", allow_pickle=False)
    require(np.array_equal(dt, np.c_[raw["expr"][:, :50], raw["jaw_pose"]]),
            "Input differs from DEEPTalk output")
    peak = 0.0
    for arm, arrays in (("B0", raw), ("G", result)):
        saved = run / arm / "flame_motion.npz"
        m = json.loads((run / arm / "manifest.json").read_text(encoding="utf-8"))
        require(m["method"] == arm and m["source"] == digest(source)
                and m["npz_sha256"] == digest(saved)
                and m["audio_sha256"] == row["wav_sha256"]
                and all(m[k] == row[k] for k in ("clip_id", "avatar", "speaker")),
                f"Cannot verify {clip} {arm} manifest")
        peak = max(peak, compare(arrays, load_motion(saved), adjusted=(arm == "G")))
    return peak


def run_pair(row, folder, output, archive=None):
    clip = row["clip_id"]
    if archive:
        folder = folder / clip
        source = folder / "raw/flame_motion.npz"
        wav = archive / "inputs" / (clip + ".wav")
        text = row["text"]
    else:
        folder = folder / clip
        source = folder / "flame_motion.npz"
        wav = folder / "speech.wav"
        text = (folder / "spoken.txt").read_text(encoding="utf-8-sig").strip()
    require(hashlib.sha256(text.encode("utf-8")).hexdigest() == row["text_sha256"],
            f"Transcript mismatch for {clip}. For arbitrary speech use python -m empaava_g.")
    same_audio = digest(wav) == row["wav_sha256"]
    if archive:
        require(same_audio, f"Archived voice mismatch for {clip}")
    with wave.open(str(wav), "rb") as w:
        # 960 samples at 24 kHz per output frame. G validates the WAV and motion.
        video_frames = (w.getnframes() + 959) // 960
    if same_audio:
        require(video_frames == int(row["frames"]), f"Frame count mismatch for {clip}")
    raw = load_motion(source)
    result = correct_motion(raw, wav=wav, text=text)
    validate_scope(raw, result)
    peak = verify_archive(archive, folder, row, source, raw, result) if archive else None
    if output:
        case = output / clip
        case.mkdir()
        for arm, arrays in (("B0", raw), ("G", result)):
            (case / arm).mkdir()
            with (case / arm / "flame_motion.npz").open("xb") as f:
                np.savez_compressed(f, **arrays)
        shutil.copyfile(wav, case / "speech.wav")
    return dict(no=row["no"], clip_id=clip, avatar=row["avatar"], first=row["first"],
                audio_matches_archive=same_audio, video_frames=video_frames,
                motion_frames=len(result["expr"]), peak_error_vs_archive=peak)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    origin = parser.add_mutually_exclusive_group(required=True)
    origin.add_argument("--inputs", type=Path, help="New matched input folders")
    origin.add_argument("--archive", type=Path, help="Local Exp_56 folder with original inputs and runs")
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--case", type=int, choices=range(1501, 1561), metavar="1501..1560")
    scope.add_argument("--all", action="store_true", help="Process all 60 in cases.csv order")
    parser.add_argument("--output", type=Path, help="New directory. Omit for in-memory archive checks.")
    args = parser.parse_args()
    if args.inputs and not args.output:
        parser.error("--inputs requires --output")
    if not os.environ.get("EMPAAVA_G_POSES"):
        parser.error("Set EMPAAVA_G_POSES as described in SETUP.md")
    rows = catalog()
    folder = args.inputs
    if args.archive:
        releases = list((args.archive / "gpu_results").glob("release-*/runs"))
        require(len(releases) == 1, "Expected exactly one Exp_56 release")
        folder = releases[0]
        protocol = json.loads((args.archive / "protocol.json").read_text(encoding="utf-8"))
        require(protocol["round"] == 56 and protocol["primary"] == "G", "Unexpected protocol")
        for r, old in zip(rows, protocol["cases"], strict=True):
            require(r["clip_id"] == old["clip_id"], "Unexpected archive order")
            r["text"] = old["text"]
    if args.output:
        args.output.mkdir(parents=True, exist_ok=False)
    records = []
    for r in rows:
        if args.all or args.case == int(r["no"]):
            result = run_pair(r, folder, args.output, args.archive)
            records.append(result)
            print("Processed", result["clip_id"], flush=True)
    if args.output:
        with (args.output / "pairs.csv").open("x", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(records[0]))
            w.writeheader()
            w.writerows(records)
    print(f"Pairs: {len(records)}. Video frames: {sum(x['video_frames'] for x in records)}. "
          f"Motion frames: {sum(x['motion_frames'] for x in records)}. "
          f"Original WAV hashes matched: {sum(x['audio_matches_archive'] for x in records)}.")
    if args.archive:
        print("Largest absolute error versus archived G:", max(x["peak_error_vs_archive"] for x in records))
    else:
        print("New run only. No comparison against archived motions.")


if __name__ == "__main__":
    main()
